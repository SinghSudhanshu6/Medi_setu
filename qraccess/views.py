"""
qraccess.views
==============
Consent-first, time-limited, scoped data access (Blueprint Section 2).
Patient (or receptionist on their behalf) generates a QR grant; any staff
member who scans it within the validity window and scope sees exactly what
was consented to, nothing more.
"""
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages

from visits.models import Visit
from .models import QRAccessGrant
from .utils import build_grant_url, generate_qr_png


@login_required
def create_grant(request, visit_id):
    visit = get_object_or_404(Visit, id=visit_id)
    if request.method == 'POST':
        scope = request.POST.get('scope', 'full_casesheet')
        grant = QRAccessGrant.objects.create(visit=visit, granted_by=visit.patient, scope=scope)
        messages.success(request, "Consent QR generated — valid 24 hours, revocable anytime.")
        return redirect('qraccess:create_grant', visit_id=visit.id)
    grants = visit.access_grants.order_by('-created_at')
    return render(request, 'qraccess/manage.html', {'visit': visit, 'grants': grants})


def grant_qr_image(request, grant_id):
    grant = get_object_or_404(QRAccessGrant, id=grant_id)
    url = build_grant_url(request, grant)
    png_bytes = generate_qr_png(url)
    return HttpResponse(png_bytes, content_type='image/png')


@login_required
def revoke_grant(request, grant_id):
    grant = get_object_or_404(QRAccessGrant, id=grant_id)
    grant.revoke()
    messages.info(request, "Access grant revoked.")
    return redirect('qraccess:create_grant', visit_id=grant.visit_id)


# Which template a scanned grant lands on — the whole point being that a
# QR generated to share "documents only" takes whoever scans it straight to
# a documents-focused page with document actions (view/download each file),
# not a generic page that happens to also show documents somewhere on it.
SCOPE_TEMPLATES = {
    'documents_only': 'qraccess/redeemed_documents.html',
    'summary_only': 'qraccess/redeemed_summary.html',
    'full_casesheet': 'qraccess/redeemed_full.html',
}


@login_required
def redeem_grant(request, token):
    """What a doctor/receptionist lands on after scanning the QR — scoped
    strictly to what the grant allows, and only while it's still valid.
    The scope picked when the QR was generated decides which page (and
    which actions) they land on, not just which data gets shown on one
    shared page."""
    grant = get_object_or_404(QRAccessGrant, token=token)
    if not grant.is_valid:
        raise Http404("This access grant has expired or been revoked.")

    context = {'grant': grant, 'visit': grant.visit}
    if grant.scope in ('full_casesheet', 'summary_only'):
        casesheet = getattr(grant.visit, 'casesheet', None)
        context['casesheet'] = casesheet
        if casesheet:
            context['casesheet_fields'] = {
                f: getattr(casesheet, f) for f in [
                    'chief_complaint', 'symptoms', 'duration', 'allergies',
                    'current_medications', 'past_history', 'lifestyle',
                ]
            }
    if grant.scope in ('full_casesheet', 'documents_only'):
        context['documents'] = grant.visit.documents.all().order_by('document_date', 'uploaded_at')

    template = SCOPE_TEMPLATES.get(grant.scope, 'qraccess/redeemed_full.html')
    return render(request, template, context)
