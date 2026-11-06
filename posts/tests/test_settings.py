from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class SettingsTests(SimpleTestCase):
    def test_locale(self):
        self.assertEqual(settings.LANGUAGE_CODE, "ja")
        self.assertEqual(settings.TIME_ZONE, "Asia/Taipei")

    def test_site_url_has_no_trailing_slash(self):
        self.assertFalse(settings.SITE_URL.endswith("/"))

    def test_db_and_media_live_in_data_dir(self):
        self.assertEqual(Path(settings.DATABASES["default"]["NAME"]).parent, settings.DATA_DIR)
        self.assertEqual(Path(settings.MEDIA_ROOT), settings.DATA_DIR / "media")
