from django.conf import settings
from django.utils import translation
from django.utils.cache import patch_vary_headers


class CookieLanguageMiddleware:
    """Pick the language from the cookie set by the topbar menu, else Japanese.

    Unlike Django's LocaleMiddleware this ignores the browser's
    Accept-Language, so first-time visitors always see the Japanese site.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.supported = {code for code, _ in settings.LANGUAGES}

    def __call__(self, request):
        if request.path.startswith("/admin/"):
            lang = "en"  # the admin is staff-only and always in English
        else:
            # ?lang=ko previews one page in a language without changing the
            # visitor's saved choice (used by the admin's preview links).
            lang = request.GET.get("lang")
            if lang not in self.supported:
                lang = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
            if lang not in self.supported:
                lang = settings.LANGUAGE_CODE
        request.LANGUAGE_CODE = lang
        # override() restores the previous language afterwards, so it never
        # leaks into whatever this thread runs next.
        with translation.override(lang):
            response = self.get_response(request)
        response.headers.setdefault("Content-Language", lang)
        patch_vary_headers(response, ("Cookie",))
        return response


THEME_COOKIE = "site_theme"


class ThemeMiddleware:
    """Which front-end design to draw: ?theme=magazine switches and remembers
    it in a cookie; otherwise the cookie, otherwise settings.SITE_THEME."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        asked = request.GET.get("theme")
        theme = asked if asked in settings.SITE_THEMES else request.COOKIES.get(THEME_COOKIE)
        if theme not in settings.SITE_THEMES:
            theme = settings.SITE_THEME
        request.site_theme = theme
        response = self.get_response(request)
        if asked in settings.SITE_THEMES:
            response.set_cookie(THEME_COOKIE, asked, max_age=60 * 60 * 24 * 365, samesite="Lax")
        patch_vary_headers(response, ("Cookie",))
        return response
