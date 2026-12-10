"""
casesheet.views
================
Doctor review/edit-before-finalizing step (Blueprint Section 2, ALREADY BUILT)
plus the new regenerate-summary action that re-runs Module C after a fresh
document upload.
"""
from django import forms
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.contrib import messages
from accounts.decorators import role_required
from accounts.models import User
import json

from visits.models import Visit
from .models import CaseSheet
from .symptom_data import MAIN_PROBLEMS, PROBLEM_SYMPTOMS


class CaseSheetForm(forms.ModelForm):
    class Meta:
        model = CaseSheet
        fields = [
            'chief_complaint', 'symptoms', 'duration', 'allergies',
            'current_medications', 'past_history', 'lifestyle', 'doctor_notes',
        ]
        widgets = {
            # chief_complaint/symptoms are driven by the main-problem +
            # symptom-checklist picker in templates/casesheet/edit.html;
            # JS keeps these hidden inputs in sync with what's picked/typed.
            'chief_complaint': forms.HiddenInput(),
            'symptoms': forms.HiddenInput(),
            **{f: forms.Textarea(attrs={'rows': 2}) for f in
               ['allergies', 'current_medications', 'past_history', 'lifestyle', 'doctor_notes']},
        }


@login_required
def edit_casesheet(request, visit_id):
    visit = get_object_or_404(Visit, id=visit_id)
    casesheet, _ = CaseSheet.objects.get_or_create(
        visit=visit, defaults={'content_language': visit.language}
    )
    if request.method == 'POST':
        form = CaseSheetForm(request.POST, instance=casesheet)
        if form.is_valid():
            form.save()
            casesheet.generate_structured_summary()
            messages.success(request, "Case sheet saved.")
            return redirect('visits:visit_detail', visit_id=visit.id)
    else:
        form = CaseSheetForm(instance=casesheet)

    # If the person reviewing this case sheet prefers a different language
    # than the patient wrote it in, show a read-only translated reference
    # panel above the (still original-language) editable fields — never
    # silently swap the editable text itself, since saving the form must
    # keep the patient's own wording intact.
    translated_fields = None
    from .translation import get_display_fields, language_name
    viewer_language = getattr(request.user, 'preferred_language', 'en') or 'en'
    if casesheet.content_language and casesheet.content_language != viewer_language:
        translated_fields, was_translated = get_display_fields(casesheet, viewer_language)
        if not was_translated:
            translated_fields = None

    return render(request, 'casesheet/edit.html', {
        'form': form, 'visit': visit, 'casesheet': casesheet,
        'main_problems': MAIN_PROBLEMS,
        'problem_symptoms_json': json.dumps(PROBLEM_SYMPTOMS),
        'translated_fields': translated_fields,
        'source_language_name': language_name(casesheet.content_language),
        'target_language_name': language_name(viewer_language),
    })


@role_required(User.Role.DOCTOR)
def finalize_casesheet(request, visit_id):
    """Only a doctor can finalize a case sheet; enforced server-side."""
    if request.method != 'POST':
        messages.error(request, "Only a doctor can finalize a case sheet.")
        return redirect('visits:visit_detail', visit_id=visit_id)
    visit = get_object_or_404(Visit, id=visit_id)
    casesheet = get_object_or_404(CaseSheet, visit=visit)
    if casesheet.finalized_at:
        messages.info(request, "This case sheet has already been finalized.")
        return redirect('visits:visit_detail', visit_id=visit.id)
    casesheet.finalized_by = request.user
    casesheet.finalized_at = timezone.now()
    casesheet.save(update_fields=['finalized_by', 'finalized_at', 'updated_at'])
    messages.success(request, "Case sheet finalized and locked to this consultation.")
    return redirect('visits:visit_detail', visit_id=visit.id)


@login_required
def regenerate_summary(request, visit_id):
    visit = get_object_or_404(Visit, id=visit_id)
    casesheet = get_object_or_404(CaseSheet, visit=visit)
    casesheet.generate_structured_summary()
    messages.info(request, "Structured summary regenerated from latest chat + documents.")
    return redirect('visits:visit_detail', visit_id=visit.id)
