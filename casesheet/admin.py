from django.contrib import admin
from .models import CaseSheet


@admin.register(CaseSheet)
class CaseSheetAdmin(admin.ModelAdmin):
    list_display = ('visit', 'chief_complaint', 'source_mode', 'is_priority', 'finalized_by')
    list_filter = ('source_mode', 'is_priority')
    readonly_fields = ('structured_summary', 'summary_generated_at')
