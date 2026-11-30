"""Django settings. All deploy-specific values come from environment variables."""

import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name: str, default: str) -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


SECRET_KEY = os.environ.get("SECRET_KEY", "dev-insecure")
DEBUG = env_bool("DEBUG", "1")
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]
SITE_URL = os.environ.get("SITE_URL", "http://localhost:8000").rstrip("/")
SITE_NAME = "グループ２"
GROUP_NAME = "EIEI"
# Social links in the sidebar; an empty value hides that icon.
INSTAGRAM_URL = os.environ.get("INSTAGRAM_URL", "https://www.instagram.com/eiei_jkt/")
X_URL = os.environ.get("X_URL", "")
# Source code link in the footer; an empty value hides it.
GITHUB_URL = os.environ.get("GITHUB_URL", "https://github.com/joey94116/blog")
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR)))
DATABASE_PATH = DATA_DIR / "db.sqlite3"

INSTALLED_APPS = [
    "modeltranslation",  # must come before django.contrib.admin
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "posts",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "posts.middleware.CookieLanguageMiddleware",
    "posts.middleware.ThemeMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "posts.context_processors.site",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATABASE_PATH,
        # Wait this long for another write to finish before "database is locked".
        "OPTIONS": {"timeout": 20},
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ja"
# Order = order in the topbar language menu. Codes follow Django's own
# (zh-hant), so the admin's built-in translations line up.
LANGUAGES = [
    ("ko", "한국어"),
    ("ja", "日本語"),
    ("zh-hant", "中文"),
]
LOCALE_PATHS = [BASE_DIR / "locale"]
# Front-end designs. A visitor can switch with ?theme=<name> (remembered in a
# cookie); SITE_THEME is what everyone else sees.
SITE_THEMES = ("classic", "magazine", "sunny", "twilight", "zine")  # sunny/twilight = magazine layout, other palettes; zine = 藍 editorial layout
SITE_THEME = os.environ.get("SITE_THEME", "twilight")  # other options: "zine" (藍), "magazine", "sunny", "classic"
# The view tests were written against the classic layout; test_theme.py
# switches theme per test with override_settings.
if sys.argv[1:2] == ["test"]:
    SITE_THEME = "classic"
LANGUAGE_COOKIE_AGE = 60 * 60 * 24 * 365
# Post/category/... fields get _ja, _ko, _zh_hant columns.
MODELTRANSLATION_DEFAULT_LANGUAGE = "ja"
MODELTRANSLATION_LANGUAGES = ("ja", "ko", "zh-hant")  # admin field order
# A post may be written in any one language; an empty field shows the
# first language (in this order) that has text.
MODELTRANSLATION_FALLBACK_LANGUAGES = ("ja", "zh-hant", "ko")
# Admin "Translate" buttons (posts/translate.py). Empty key = disabled.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.6-flash")
# Used when GEMINI_MODEL keeps answering "overloaded"; empty = no fallback.
GEMINI_FALLBACK_MODEL = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite")
TIME_ZONE = "Asia/Taipei"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
# collectstatic target for production (PythonAnywhere maps /static/ here).
STATIC_ROOT = Path(os.environ.get("STATIC_ROOT", str(BASE_DIR / "staticfiles")))
MEDIA_URL = "/media/"
MEDIA_ROOT = DATA_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- Production hardening (DEBUG=0) ----
if not DEBUG:
    if SECRET_KEY in ("", "dev-insecure", "dev-insecure-change-me"):
        raise ImproperlyConfigured("Set a real SECRET_KEY when DEBUG=0.")
    # PythonAnywhere terminates HTTPS and forwards X-Forwarded-Proto.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
