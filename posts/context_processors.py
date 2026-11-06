from django.conf import settings


def site(request):
    return {
        "SITE_NAME": settings.SITE_NAME,
        "SITE_URL": settings.SITE_URL,
        "INSTAGRAM_URL": settings.INSTAGRAM_URL,
        "X_URL": settings.X_URL,
    }
