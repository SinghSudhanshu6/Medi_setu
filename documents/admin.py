from django.contrib import admin
from .models import PatientDocument


@admin.register(PatientDocument)
class PatientDocumentAdmin(admin.ModelAdmin):
    list_display = ('visit', 'document_type', 'document_date', 'is_processed', 'uploaded_at')
    list_filter = ('document_type', 'is_processed')
    readonly_fields = ('extracted_text', 'extracted_medicine_names', 'ocr_confidence_note')
