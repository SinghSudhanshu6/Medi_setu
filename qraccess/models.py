"""
qraccess.models
================
QRAccessGrant — scoped, time-limited, revocable data access
(Blueprint Section 2, ALREADY BUILT; reframed in the pitch as the local
analog of ABDM-style consent, Section 4 Priority 5 / Section 7).
"""
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class QRAccessGrantQuerySet(models.QuerySet):
    def active(self):
        return self.filter(revoked=False, expires_at__gt=timezone.now())


class QRAccessGrant(models.Model):
    SCOPE_CHOICES = [
        ('full_casesheet', 'Full case sheet'),
        ('summary_only', 'Structured summary only'),
        ('documents_only', 'Uploaded documents only'),
    ]

    visit = models.ForeignKey('visits.Visit', on_delete=models.CASCADE, related_name='access_grants')
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='granted_qr_access', limit_choices_to={'role': 'patient'}
    )
    token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    scope = models.CharField(max_length=20, choices=SCOPE_CHOICES, default='full_casesheet')
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    revoked = models.BooleanField(default=False)
    revoked_at = models.DateTimeField(null=True, blank=True)

    objects = QRAccessGrantQuerySet.as_manager()

    def save(self, *args, **kwargs):
        if not self.expires_at:
            from django.conf import settings as dj_settings
            hours = getattr(dj_settings, 'QR_GRANT_VALIDITY_HOURS', 24)
            self.expires_at = timezone.now() + timezone.timedelta(hours=hours)
        super().save(*args, **kwargs)

    @property
    def is_valid(self):
        return not self.revoked and self.expires_at > timezone.now()

    def revoke(self):
        self.revoked = True
        self.revoked_at = timezone.now()
        self.save(update_fields=['revoked', 'revoked_at'])

    def __str__(self):
        return f"QRAccessGrant({self.visit}) scope={self.scope} valid={self.is_valid}"
