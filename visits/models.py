"""
visits.models
=============
Visit is the spine of the whole system (Blueprint Section 2/5):
CaseSheet -> Visit -> Consultation -> Prescription -> Pharmacy Queue.
Every intake mode (self-fill, AI chat, receptionist-assisted) and every new
module (voice, OCR, red-flag detection) ultimately writes onto this record.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class VisitQuerySet(models.QuerySet):
    def today(self):
        return self.filter(created_at__date=timezone.localdate())

    def waiting(self):
        return self.filter(status=Visit.Status.WAITING)

    def priority_first(self):
        """Red-flag visits (CaseSheet.is_priority) float to the top of the
        queue — Blueprint Section 4, Priority 3."""
        return self.select_related('casesheet').order_by(
            models.F('casesheet__is_priority').desc(nulls_last=True),
            'created_at',
        )


class Visit(models.Model):
    class Status(models.TextChoices):
        WAITING = 'waiting', 'Waiting'
        INTAKE_IN_PROGRESS = 'intake', 'Intake in progress'
        READY_FOR_DOCTOR = 'ready', 'Ready for doctor'
        IN_CONSULTATION = 'consultation', 'In consultation'
        DIAGNOSED = 'diagnosed', 'Diagnosed'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    class IntakeMode(models.TextChoices):
        SELF_FILL = 'self_fill', 'Self-fill wizard'
        AI_CHAT = 'ai_chat', 'AI Chat Assistant'
        RECEPTIONIST = 'receptionist', 'Receptionist-assisted'

    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='visits', limit_choices_to={'role': 'patient'}
    )
    receptionist = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='assisted_visits', limit_choices_to={'role': 'receptionist'}
    )
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='doctor_visits', limit_choices_to={'role': 'doctor'}
    )
    department = models.ForeignKey(
        'accounts.Department', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='visits',
        help_text="Set by the receptionist when starting the visit; drives auto-assignment of `doctor`."
    )
    token_number = models.PositiveIntegerField(editable=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.WAITING)
    intake_mode = models.CharField(max_length=20, choices=IntakeMode.choices, default=IntakeMode.SELF_FILL)
    language = models.CharField(max_length=5, default='en')
    created_at = models.DateTimeField(auto_now_add=True)
    consultation_started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    objects = VisitQuerySet.as_manager()

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Visit #{self.token_number} — {self.patient}"

    def save(self, *args, **kwargs):
        if not self.token_number:
            today_count = Visit.objects.today().count()
            self.token_number = today_count + 1
        super().save(*args, **kwargs)

    @property
    def is_priority(self):
        return hasattr(self, 'casesheet') and self.casesheet.is_priority
