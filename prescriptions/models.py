"""
prescriptions.models
=====================
Structured prescription -> auto PharmacyQueueItem -> bilingual PDF slip
(Blueprint Section 2, ALREADY BUILT). Saving a Prescription auto-creates
matching PharmacyQueueItem rows so the pharmacist's queue always mirrors
what the doctor just prescribed.
"""
from django.conf import settings
from django.db import models


class Prescription(models.Model):
    visit = models.OneToOneField('visits.Visit', on_delete=models.CASCADE, related_name='prescription')
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='prescriptions', limit_choices_to={'role': 'doctor'}
    )
    diagnosis = models.CharField(max_length=255, blank=True)
    advice = models.TextField(blank=True, help_text="Rest, diet, follow-up instructions, etc.")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Prescription for {self.visit}"


class PrescriptionItem(models.Model):
    class Frequency(models.TextChoices):
        OD = 'OD', 'Once daily'
        BD = 'BD', 'Twice daily'
        TDS = 'TDS', 'Thrice daily'
        QID = 'QID', 'Four times daily'
        SOS = 'SOS', 'As needed (SOS)'
        STAT = 'STAT', 'Immediately (STAT)'

    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name='items')
    medicine_name = models.CharField(max_length=150)
    dosage = models.CharField(max_length=50, blank=True, help_text="e.g. '500mg'")
    frequency = models.CharField(max_length=10, choices=Frequency.choices, default=Frequency.BD)
    duration_days = models.PositiveIntegerField(default=5)
    instructions = models.CharField(max_length=255, blank=True, help_text="e.g. 'After food'")

    def __str__(self):
        return f"{self.medicine_name} {self.dosage} {self.frequency}"


class LabTestOrder(models.Model):
    """Diagnostic tests the doctor recommends alongside the prescription
    (e.g. 'Fasting Blood Sugar', 'CBC') — kept separate from medicines so
    the lab/reception side can track sample collection independently of
    the pharmacy queue."""
    class Status(models.TextChoices):
        ORDERED = 'ordered', 'Ordered'
        SAMPLE_COLLECTED = 'sample_collected', 'Sample collected'
        REPORT_READY = 'report_ready', 'Report ready'

    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name='test_orders')
    test_name = models.CharField(max_length=150, help_text="e.g. 'Fasting Blood Sugar', 'CBC', 'HbA1c'")
    instructions = models.CharField(max_length=255, blank=True, help_text="e.g. 'Fasting required'")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ORDERED)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.test_name} — {self.get_status_display()}"
