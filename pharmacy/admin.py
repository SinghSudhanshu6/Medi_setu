from django.contrib import admin
from .models import PharmacyQueueItem


@admin.register(PharmacyQueueItem)
class PharmacyQueueItemAdmin(admin.ModelAdmin):
    list_display = ('prescription_item', 'status', 'dispensed_by', 'dispensed_at')
    list_filter = ('status',)
