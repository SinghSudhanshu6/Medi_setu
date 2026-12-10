"""
documents.models
=================
Module B — Document Digitization (Blueprint Section 3/4, Priority 1).
Patient photographs/uploads old prescriptions, lab reports, discharge
summaries; OCR extracts raw text; simple rules pull out probable medicine
names and dates so Section 2's "chronological timeline of prior documents"
can just be a date-sort of this table.
"""
from django.conf import settings
from django.db import models


class PatientDocument(models.Model):
    class DocumentType(models.TextChoices):
        PRESCRIPTION = 'prescription', 'Old Prescription'
        LAB_REPORT = 'lab_report', 'Lab Report'
        DISCHARGE_SUMMARY = 'discharge_summary', 'Discharge Summary'
        OTHER = 'other', 'Other'

    visit = models.ForeignKey('visits.Visit', on_delete=models.CASCADE, related_name='documents')
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    document_type = models.CharField(max_length=20, choices=DocumentType.choices, default=DocumentType.OTHER)
    title = models.CharField(
        max_length=150, blank=True,
        help_text="Optional name for this document, e.g. 'Blood test — March 2024'. "
                   "Falls back to the document type if left blank.",
    )
    image = models.ImageField(upload_to='documents/%Y/%m/')

    # --- OCR output (pytesseract + Pillow, reused from the Land Records project) ---
    extracted_text = models.TextField(blank=True)
    extracted_medicine_names = models.JSONField(default=list, blank=True)
    document_date = models.DateField(
        null=True, blank=True,
        help_text="Best-guess date parsed from the document text, used for the timeline sort."
    )
    ocr_confidence_note = models.CharField(
        max_length=255, blank=True,
        help_text="e.g. 'low confidence — please verify' when OCR text is very short/garbled."
    )
    is_processed = models.BooleanField(default=False)

    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['document_date', 'uploaded_at']

    def __str__(self):
        return f"{self.display_name} — {self.visit}"

    @property
    def display_name(self):
        """The name patients/doctors actually see: their own custom title
        if they gave one, otherwise the document type."""
        return self.title.strip() if self.title and self.title.strip() else self.get_document_type_display()

    @property
    def structured_fields(self):
        """On-demand, un-stored structuring of this one document's OCR text
        (patient name, vitals, diagnosis, medicine lines, ...) — used to
        render a readable per-document card instead of a wall of raw text.
        Cheap regex-based extraction, safe to compute per request."""
        from .ocr_utils import extract_medical_fields
        if not hasattr(self, '_structured_fields_cache'):
            self._structured_fields_cache = extract_medical_fields(self.extracted_text or '')
        return self._structured_fields_cache
