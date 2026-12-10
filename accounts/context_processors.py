"""
accounts.context_processors
=============================
base.html's sidebar is rendered on *every* page, not just the patient
dashboard — so nav links like "Case Sheet" / "QR Code" that need today's
Visit id can't rely on a view-local `visit` variable (only
visits.patient_dashboard sets one). This makes today's active visit
available everywhere a patient is logged in, so the sidebar can link
straight to the real page instead of falling back to the dashboard for
everything.
"""
from django.utils import timezone


def patient_nav_visit(request):
    user = getattr(request, 'user', None)
    if not (user and user.is_authenticated and getattr(user, 'is_patient', False)):
        return {}

    from visits.models import Visit
    visit = Visit.objects.filter(
        patient=user, created_at__date=timezone.localdate()
    ).exclude(status=Visit.Status.CANCELLED).order_by('-created_at').first()
    return {'nav_visit': visit}
