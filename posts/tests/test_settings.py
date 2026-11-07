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


class ProductionSettingsTests(SimpleTestCase):
    def reload_with(self, env):
        import importlib, os
        from unittest import mock
        import config.settings as conf
        from types import SimpleNamespace
        try:
            with mock.patch.dict(os.environ, env, clear=False):
                # Snapshot: the finally-reload below mutates the same module.
                return SimpleNamespace(**vars(importlib.reload(conf)))
        finally:
            for name in ("SECURE_PROXY_SSL_HEADER", "SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE"):
                conf.__dict__.pop(name, None)
            importlib.reload(conf)

    def test_production_refuses_dev_secret_key(self):
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured):
            self.reload_with({"DEBUG": "0", "SECRET_KEY": "dev-insecure"})

    def test_production_security_flags(self):
        conf = self.reload_with({"DEBUG": "0", "SECRET_KEY": "x" * 50})
        self.assertTrue(conf.SESSION_COOKIE_SECURE)
        self.assertTrue(conf.CSRF_COOKIE_SECURE)
        self.assertEqual(conf.SECURE_PROXY_SSL_HEADER, ("HTTP_X_FORWARDED_PROTO", "https"))

    def test_static_root_configurable(self):
        conf = self.reload_with({"STATIC_ROOT": "/tmp/collected"})
        self.assertEqual(str(conf.STATIC_ROOT), "/tmp/collected")
