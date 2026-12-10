"""
qraccess.utils
==============
Generates the actual QR code image (qrcode + Pillow) encoding a scoped,
time-limited access URL for a QRAccessGrant. Blueprint Section 6 tech
stack: "qrcode + Django QRAccessGrant model".
"""
import io

import qrcode
from django.urls import reverse


def build_grant_url(request, grant) -> str:
    path = reverse('qraccess:redeem', args=[str(grant.token)])
    return request.build_absolute_uri(path)


def generate_qr_png(data: str) -> bytes:
    img = qrcode.make(data)
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    return buffer.getvalue()
