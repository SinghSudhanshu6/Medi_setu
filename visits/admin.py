from django.contrib import admin
from .models import Visit


@admin.register(Visit)
class VisitAdmin(admin.ModelAdmin):
    list_display = ('token_number', 'patient', 'department', 'doctor', 'status', 'intake_mode', 'is_priority', 'created_at')
    list_filter = ('status', 'intake_mode', 'department', 'language')
    search_fields = ('patient__username', 'patient__first_name', 'patient__last_name')
