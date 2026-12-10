"""
accounts.credentials
=====================
Generates a temporary login for a patient the receptionist registers on
their behalf (walk-in patients with no phone/app, low literacy, etc.).
The username/password are short and readable — no ambiguous characters
(0/O, 1/l/I) — since they're printed on a physical token slip and typed by
a patient who may be doing this for the first time in their life.
"""
import io
import random
import string

import qrcode
from django.utils.crypto import get_random_string

READABLE_ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'  # no 0/O/1/I/L


def generate_username(User) -> str:
    """PT + 5 digits, retried until unique. e.g. PT48213"""
    while True:
        candidate = 'PT' + ''.join(random.choices(string.digits, k=5))
        if not User.objects.filter(username=candidate).exists():
            return candidate


def generate_temp_password() -> str:
    """8-character readable temporary password, e.g. 'X7K9QPRT'."""
    return get_random_string(8, allowed_chars=READABLE_ALPHABET)


def build_qr_login_url(request, qr_token) -> str:
    from django.urls import reverse
    path = reverse('accounts:qr_login', args=[str(qr_token.token)])
    return request.build_absolute_uri(path)


def generate_qr_png(data: str) -> bytes:
    """Renders a QR code PNG encoding the given URL/text."""
    img = qrcode.make(data)
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    return buffer.getvalue()
