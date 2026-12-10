"""
documents.views
================
'Scan' step of the patient journey (Blueprint Section 3): patient
photographs old prescriptions/reports; OCR extracts and timelines them.
After every upload we regenerate the CaseSheet's Module C structured
summary so the doctor's view always reflects the latest documents.
"""
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages

from visits.models import Visit
from casesheet.models import CaseSheet
from .models import PatientDocument
from .ocr_utils import run_ocr


class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = PatientDocument
        fields = ['title', 'document_type', 'image']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': "e.g. Blood test — March 2024 (optional)"}),
        }


@login_required
def upload_document(request, visit_id):
    visit = get_object_or_404(Visit, id=visit_id)
    if request.method == 'POST':
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.visit = visit
            doc.uploaded_by = request.user
            doc.save()
            _process(doc)
            messages.success(request, "Document uploaded and scanned.")
            return redirect('documents:timeline', visit_id=visit.id)
    else:
        form = DocumentUploadForm()
    return render(request, 'documents/upload.html', {'form': form, 'visit': visit})


def _process(doc: PatientDocument):
    result = run_ocr(doc.image)
    doc.extracted_text = result['extracted_text']
    doc.extracted_medicine_names = result['extracted_medicine_names']
    doc.document_date = result['document_date']
    doc.ocr_confidence_note = result['confidence_note']
    doc.is_processed = True
    doc.save()

    casesheet, _ = CaseSheet.objects.get_or_create(
        visit=doc.visit, defaults={'content_language': doc.visit.language}
    )
    casesheet.generate_structured_summary()


def _can_view_documents(user, visit):
    if getattr(user, 'is_doctor', False):
        return True
    if getattr(user, 'is_receptionist', False) or getattr(user, 'is_admin_role', False):
        return True
    return visit.patient_id == user.id


def _can_manage_documents(user, visit):
    """Upload/re-scan/remove — the patient themselves, or reception/admin
    acting on their behalf. Doctors can look but not touch (Module C stays
    the single place a doctor edits/confirms anything)."""
    if getattr(user, 'is_receptionist', False) or getattr(user, 'is_admin_role', False):
        return True
    return visit.patient_id == user.id


@login_required
def document_timeline(request, visit_id):
    """Named, chronological list of a patient's prior documents (Blueprint
    Section 2) — with the actual scanned image and the per-document
    structured fields, not just a raw OCR dump.

    Both the patient who submitted them and the doctor treating them can
    open this page; the doctor's copy is read-only (no re-scan/remove),
    and the structured summary on the visit page still gives the doctor a
    single merged view — this is the "look at exactly what was uploaded"
    view alongside it."""
    visit = get_object_or_404(Visit, id=visit_id)
    if not _can_view_documents(request.user, visit):
        raise PermissionDenied("You don't have access to this visit's documents.")
    documents = visit.documents.all().order_by('document_date', 'uploaded_at')
    can_manage = _can_manage_documents(request.user, visit)
    return render(request, 'documents/timeline.html', {
        'visit': visit, 'documents': documents, 'can_manage': can_manage,
    })


@login_required
def reprocess_document(request, doc_id):
    doc = get_object_or_404(PatientDocument, id=doc_id)
    _process(doc)
    messages.info(request, "Document re-scanned.")
    return redirect('documents:timeline', visit_id=doc.visit_id)


@login_required
def delete_document(request, doc_id):
    """Lets a patient reset/undo a document they uploaded — e.g. a blurry
    photo or the wrong report — before the doctor reviews it. Only the
    patient it belongs to (or reception, who can upload on a patient's
    behalf) can remove it; the structured summary is regenerated right
    after so it stops referencing the removed document."""
    doc = get_object_or_404(PatientDocument, id=doc_id)
    visit = doc.visit
    is_owner = visit.patient_id == request.user.id
    can_manage = getattr(request.user, 'is_receptionist', False) or getattr(request.user, 'is_admin_role', False)
    if not (is_owner or can_manage):
        raise PermissionDenied("You can't remove this document.")

    if request.method == 'POST':
        doc.delete()
        casesheet = getattr(visit, 'casesheet', None)
        if casesheet:
            casesheet.generate_structured_summary()
        messages.success(request, "Document removed.")
        return redirect('documents:timeline', visit_id=visit.id)

    return render(request, 'documents/confirm_delete.html', {'document': doc, 'visit': visit})
