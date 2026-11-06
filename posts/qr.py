"""Share URL and QR code generation for posts."""

import io

import qrcode
from django.conf import settings


def share_url(post) -> str:
    # reverse() already IRI→URI encodes non-ASCII slugs.
    return settings.SITE_URL + post.get_absolute_url()


def qr_png(url: str) -> bytes:
    img = qrcode.make(url, box_size=10, border=4)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
