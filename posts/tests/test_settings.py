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
        # DATABASES["default"]["NAME"] is swapped by the test runner, so check the source setting.
        self.assertEqual(settings.DATABASE_PATH.parent, settings.DATA_DIR)
        self.assertEqual(Path(settings.MEDIA_ROOT), settings.DATA_DIR / "media")

    def test_csrf_trusted_origins_from_env(self):
        import importlib, os
        from unittest import mock
        import config.settings as conf
        with mock.patch.dict(os.environ, {"CSRF_TRUSTED_ORIGINS": "https://*.app.github.dev, https://x.example"}):
            reloaded = importlib.reload(conf)
            self.assertEqual(reloaded.CSRF_TRUSTED_ORIGINS, ["https://*.app.github.dev", "https://x.example"])
        importlib.reload(conf)
