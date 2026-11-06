import io

from django.test import TestCase, override_settings
from PIL import Image

from posts.qr import qr_png, share_url
from posts.tests.factories import make_post


class QrTests(TestCase):
    @override_settings(SITE_URL="https://example.com")
    def test_share_url_is_absolute(self):
        self.assertEqual(share_url(make_post(slug="abc")), "https://example.com/p/abc/")

    @override_settings(SITE_URL="https://example.com")
    def test_share_url_percent_encodes_japanese(self):
        self.assertEqual(share_url(make_post(slug="生活")), "https://example.com/p/%E7%94%9F%E6%B4%BB/")

    def test_qr_png_is_valid_png(self):
        img = Image.open(io.BytesIO(qr_png("https://example.com/")))
        self.assertEqual(img.format, "PNG")
