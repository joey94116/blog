import os

from django.conf import settings
from django.contrib.staticfiles import finders


def _asset_version(path: str) -> int:
    # Changes whenever the file is edited, so browsers re-fetch it.
    found = finders.find(path)
    return int(os.path.getmtime(found)) if found else 0


def site(request):
    return {
        "SITE_NAME": settings.SITE_NAME,
        "SITE_URL": settings.SITE_URL,
        "CSS_VERSION": _asset_version("posts/style.css"),
    }
