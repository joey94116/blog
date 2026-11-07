#!/usr/bin/env bash
# Runs every time the Codespace starts: point share links/QR/OG at the
# Codespace's public URL, then start the dev server in the background.
set -euo pipefail
if [[ -n "${CODESPACE_NAME:-}" && -n "${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-}" ]]; then
  export SITE_URL="https://${CODESPACE_NAME}-8000.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}"
fi
echo "SITE_URL=${SITE_URL:-http://localhost:8000}"
python manage.py migrate --noinput
nohup python manage.py runserver 0.0.0.0:8000 > /tmp/runserver.log 2>&1 &
echo "Django dev server started on port 8000 (log: /tmp/runserver.log)"
