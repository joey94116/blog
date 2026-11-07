# PythonAnywhere WSGI file for this blog.
# Copy this whole file into the WSGI file linked on the PythonAnywhere "Web"
# tab (/var/www/<username>_pythonanywhere_com_wsgi.py). Secrets live in
# ~/blog/.env.production, not here.
import os
import sys
from pathlib import Path

PROJECT = Path.home() / "blog"
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

env_file = PROJECT / ".env.production"
if env_file.exists():
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()
