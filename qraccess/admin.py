from django.contrib import admin
from .models import QRAccessGrant


@admin.register(QRAccessGrant)
class QRAccessGrantAdmin(admin.ModelAdmin):
    list_display = ('visit', 'scope', 'created_at', 'expires_at', 'revoked')
    list_filter = ('scope', 'revoked')
    readonly_fields = ('token',)
