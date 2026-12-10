from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from .models import User, Department, PatientLoginQRToken


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'doctor_count', 'is_active')
    search_fields = ('name',)

    @admin.display(description='Doctors')
    def doctor_count(self, obj):
        return obj.doctors.filter(role=User.Role.DOCTOR).count()


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ('username', 'get_full_name', 'role', 'department', 'phone_number', 'preferred_language', 'is_active')
    list_filter = ('role', 'department', 'preferred_language', 'is_active')
    fieldsets = DjangoUserAdmin.fieldsets + (
        ('MediSetu profile', {
            'fields': ('role', 'department', 'phone_number', 'preferred_language', 'date_of_birth', 'is_low_literacy_mode')
        }),
    )


@admin.register(PatientLoginQRToken)
class PatientLoginQRTokenAdmin(admin.ModelAdmin):
    list_display = ('user', 'created_at', 'expires_at', 'used', 'used_at')
    list_filter = ('used',)
    readonly_fields = ('token',)
