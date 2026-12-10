"""
pharmacy.models
================
Auto-populated from PrescriptionItem the moment a doctor saves a
prescription (Blueprint Section 2, ALREADY BUILT).
"""
from django.db import models


class PharmacyQueueItem(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        DISPENSED = 'dispensed', 'Dispensed'
        OUT_OF_STOCK = 'out_of_stock', 'Out of stock'

    prescription_item = models.OneToOneField(
        'prescriptions.PrescriptionItem', on_delete=models.CASCADE, related_name='queue_item'
    )
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    dispensed_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        limit_choices_to={'role': 'pharmacist'}
    )
    dispensed_at = models.DateTimeField(null=True, blank=True)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['added_at']

    def __str__(self):
        return f"{self.prescription_item} — {self.status}"
