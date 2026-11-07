#!/usr/bin/env bash
# One-time setup when the Codespace is created: database + sample content.
set -euo pipefail
mkdir -p "$DATA_DIR/media"
python manage.py migrate --noinput
python manage.py seed_sample
