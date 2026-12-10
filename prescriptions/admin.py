from django.contrib import admin
from .models import Prescription, PrescriptionItem, LabTestOrder


class PrescriptionItemInline(admin.TabularInline):
    model = PrescriptionItem
    extra = 1


class LabTestOrderInline(admin.TabularInline):
    model = LabTestOrder
    extra = 1


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ('visit', 'doctor', 'diagnosis', 'created_at')
    inlines = [PrescriptionItemInline, LabTestOrderInline]


@admin.register(LabTestOrder)
class LabTestOrderAdmin(admin.ModelAdmin):
    list_display = ('test_name', 'prescription', 'status', 'updated_at')
    list_filter = ('status',)
