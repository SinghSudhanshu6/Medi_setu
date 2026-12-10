"""
accounts.models
================
Five-role architecture kept exactly as in the original Django Patient Case
Taking System prototype (Blueprint Section 3): patient / receptionist /
doctor / pharmacist / admin — all sharing one auth model so every other app
(visits, casesheet, documents, prescriptions, pharmacy, qraccess) can key off
`request.user.role`.
"""
import uuid

from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.db import models
from django.utils import timezone


class Department(models.Model):
    """A hospital department (General Medicine, Orthopedics, ...). Holds
    many doctors (User.department, role=doctor). Receptionist picks a
    Department when starting a visit; the visit is then auto-routed to a
    doctor in that department (visits.services.assign_doctor)."""
    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class User(AbstractUser):
    class Role(models.TextChoices):
        PATIENT = 'patient', 'Patient'
        RECEPTIONIST = 'receptionist', 'Receptionist'
        DOCTOR = 'doctor', 'Doctor'
        PHARMACIST = 'pharmacist', 'Pharmacist'
        ADMIN = 'admin', 'Admin'

    class Language(models.TextChoices):
        ENGLISH = 'en', 'English'
        HINDI = 'hi', 'Hindi'
        MARATHI = 'mr', 'Marathi'
        BENGALI = 'bn', 'Bengali'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PATIENT)
    phone_number = models.CharField(max_length=15, blank=True)
    preferred_language = models.CharField(
        max_length=5, choices=Language.choices, default=Language.ENGLISH,
        help_text="Drives multilingual UI + read-aloud consent screen for low-literacy users."
    )
    date_of_birth = models.DateField(null=True, blank=True)
    is_low_literacy_mode = models.BooleanField(
        default=False,
        help_text="Enables icon-driven, voice-first, read-aloud UI (UI/UX role, Section 9)."
    )

    # --- receptionist-assisted registration (walk-in patients with no
    # phone/app, or who can't self-register) ---
    must_change_password = models.BooleanField(
        default=False,
        help_text="True for receptionist-issued temporary passwords. "
                   "Patient is forced to set their own password on first login."
    )
    registered_by = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='patients_registered', limit_choices_to={'role': 'receptionist'}
    )

    # --- department routing (multiple doctors per department; receptionist
    # picks a department when starting a visit and the system auto-assigns
    # the least-busy doctor in it — see visits.services.assign_doctor) ---
    department = models.ForeignKey(
        'accounts.Department', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='doctors', limit_choices_to={'role': 'doctor'},
        help_text="Doctor's department. Only meaningful for role=doctor."
    )

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    @property
    def is_patient(self):
        return self.role == self.Role.PATIENT

    @property
    def is_receptionist(self):
        return self.role == self.Role.RECEPTIONIST

    @property
    def is_doctor(self):
        return self.role == self.Role.DOCTOR

    @property
    def is_pharmacist(self):
        return self.role == self.Role.PHARMACIST

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN


class PatientLoginQRToken(models.Model):
    """A one-time, time-limited QR login token printed on a receptionist-
    issued token slip. Scanning it logs the patient straight in (no typing
    the temp username/password on a shared kiosk) and drops them on the
    change-password page, since it's still a receptionist-issued temporary
    credential under the hood (User.must_change_password).
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='login_qr_tokens', limit_choices_to={'role': 'patient'}
    )
    token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)
    used_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.expires_at:
            hours = getattr(settings, 'QR_LOGIN_VALIDITY_HOURS', 24)
            self.expires_at = timezone.now() + timezone.timedelta(hours=hours)
        super().save(*args, **kwargs)

    @property
    def is_valid(self):
        return not self.used and self.expires_at > timezone.now()

    def mark_used(self):
        self.used = True
        self.used_at = timezone.now()
        self.save(update_fields=['used', 'used_at'])

    def __str__(self):
        return f"PatientLoginQRToken({self.user_id}) used={self.used}"
