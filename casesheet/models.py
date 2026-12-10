"""
casesheet.models
=================
CaseSheet — the single structured, physician-ready record that every intake
mode (self-fill / AI chat / receptionist) writes into (Blueprint Section 2,
"ALREADY BUILT"). is_priority is the new red-flag field from Section 4.
structured_summary is Module C: it merges the conversation with digitized
documents into one doctor-facing summary the moment the patient enters the
room.
"""
from django.conf import settings
from django.db import models


class CaseSheet(models.Model):
    visit = models.OneToOneField('visits.Visit', on_delete=models.CASCADE, related_name='casesheet')

    # --- core structured fields (ALREADY BUILT) ---
    chief_complaint = models.CharField(max_length=255, blank=True)
    symptoms = models.TextField(blank=True, help_text="Comma-separated or free text.")
    duration = models.CharField(max_length=100, blank=True, help_text="e.g. '3 days', 'since morning'.")
    allergies = models.TextField(blank=True)
    current_medications = models.TextField(blank=True)
    past_history = models.TextField(blank=True)
    lifestyle = models.TextField(blank=True, help_text="Smoking, alcohol, diet, occupation, etc.")

    # --- BUILD: cross-language case sheet (patient writes in their own
    # preferred language; the doctor should never have to read it in that
    # language). Snapshot of Visit.language at the moment the patient
    # actually typed these fields — kept on the CaseSheet itself (not just
    # looked up via visit.language) because it must never silently change
    # if the visit record is edited later. See casesheet.translation. ---
    content_language = models.CharField(
        max_length=5, default='en',
        help_text="Language the patient actually entered chief_complaint/symptoms/etc. in."
    )

    source_mode = models.CharField(
        max_length=20, choices=[
            ('self_fill', 'Self-fill wizard'),
            ('ai_chat', 'AI Chat Assistant'),
            ('receptionist', 'Receptionist-assisted'),
        ], default='self_fill'
    )

    # --- BUILD FOR SIH: red-flag detection (Section 4, Priority 3) ---
    is_priority = models.BooleanField(default=False)
    red_flag_reasons = models.TextField(blank=True, help_text="Which rule(s) triggered is_priority.")

    # --- BUILD FOR SIH: Module C, structured summary merging chat + OCR docs ---
    structured_summary = models.TextField(
        blank=True,
        help_text="Auto-generated merge of conversation + digitized documents. Doctor edits/confirms — never autonomous."
    )
    summary_generated_at = models.DateTimeField(null=True, blank=True)

    # --- doctor review step (ALREADY BUILT) ---
    doctor_notes = models.TextField(blank=True)
    finalized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='finalized_casesheets', limit_choices_to={'role': 'doctor'}
    )
    finalized_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"CaseSheet for {self.visit}"

    def generate_structured_summary(self):
        """Build a physician-readable summary from intake fields and OCR docs."""
        from django.utils import timezone
        from documents.ocr_utils import format_medical_document

        lines = [f"CHIEF COMPLAINT: {self.chief_complaint or '-'}"]
        lines.append(f"DURATION: {self.duration or '-'}")
        lines.append(f"SYMPTOMS: {self.symptoms or '-'}")
        lines.append(f"ALLERGIES: {self.allergies or 'None reported'}")
        lines.append(f"CURRENT MEDICATIONS: {self.current_medications or 'None reported'}")
        lines.append(f"PAST HISTORY: {self.past_history or '-'}")
        lines.append(f"LIFESTYLE: {self.lifestyle or '-'}")
        if self.is_priority:
            lines.append(f"\n*** RED FLAG *** {self.red_flag_reasons}")
        documents = self.visit.documents.all().order_by('document_date', 'uploaded_at')
        if documents.exists():
            lines.append("\n--- PRIOR DOCUMENTS (OCR, STRUCTURED) ---")
            for doc in documents:
                date_label = doc.document_date or doc.uploaded_at.date()
                lines.append(format_medical_document(doc.get_document_type_display(), date_label, doc.extracted_text or '', doc.ocr_confidence_note or ''))
        self.structured_summary = "\n".join(lines)
        self.summary_generated_at = timezone.now()
        self.save(update_fields=['structured_summary', 'summary_generated_at'])
        return self.structured_summary



class CaseSheetTranslation(models.Model):
    """Cached machine translation of one CaseSheet's free-text fields into
    one target language (typically the viewing doctor's preferred_language).
    Regenerated lazily (casesheet.translation.get_display_fields) whenever
    the source CaseSheet has changed since this row was last built — never
    replaces the patient's original wording, which always stays on
    CaseSheet itself untouched."""
    casesheet = models.ForeignKey(CaseSheet, on_delete=models.CASCADE, related_name='translations')
    language = models.CharField(max_length=5)

    chief_complaint = models.CharField(max_length=255, blank=True)
    symptoms = models.TextField(blank=True)
    duration = models.CharField(max_length=100, blank=True)
    allergies = models.TextField(blank=True)
    current_medications = models.TextField(blank=True)
    past_history = models.TextField(blank=True)
    lifestyle = models.TextField(blank=True)

    # Mirrors CaseSheet.updated_at at generation time, so we can tell a
    # cached translation is stale without re-translating on every request.
    source_updated_at = models.DateTimeField(null=True, blank=True)
    generated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [('casesheet', 'language')]

    def __str__(self):
        return f"Translation of CaseSheet #{self.casesheet_id} -> {self.language}"
