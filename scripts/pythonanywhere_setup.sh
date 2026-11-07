#!/usr/bin/env bash
# Run on PythonAnywhere (in a Bash console), from ~/blog:
#   bash scripts/pythonanywhere_setup.sh [content.tar.gz]
# Creates the venv, writes .env.production (first run only), migrates,
# collects static files, and optionally loads content packed locally with
# scripts/pack_content.sh. Safe to re-run after `git pull`.
set -euo pipefail
cd "$(dirname "$0")/.."
user="$(whoami)"
host="${user}.pythonanywhere.com"

py=""
for v in python3.13 python3.12 python3.11 python3.10; do
  if command -v "$v" >/dev/null; then py="$v"; break; fi
done
[[ -n "$py" ]] || { echo "Python 3.10+ が見つかりません" >&2; exit 1; }

if [[ ! -d .venv ]]; then "$py" -m venv .venv; fi
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

if [[ ! -f .env.production ]]; then
  secret="$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(50))')"
  cat > .env.production <<ENV
DEBUG=0
SECRET_KEY=${secret}
ALLOWED_HOSTS=${host}
CSRF_TRUSTED_ORIGINS=https://${host}
SITE_URL=https://${host}
DATA_DIR=${HOME}/blog-data
STATIC_ROOT=${HOME}/blog/staticfiles
ENV
  chmod 600 .env.production
  echo ".env.production を作成しました（SECRET_KEY は自動生成）。"
fi

set -a; source .env.production; set +a
mkdir -p "$DATA_DIR/media"
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py collectstatic --noinput -v 0

if [[ -n "${1:-}" ]]; then
  tmp="$(mktemp -d)"
  tar -xzf "$1" -C "$tmp"
  .venv/bin/python manage.py loaddata "$tmp/content.json"
  if [[ -d "$tmp/media" ]]; then cp -r "$tmp/media/." "$DATA_DIR/media/"; fi
  rm -rf "$tmp"
  echo "記事と画像を読み込みました。"
fi

cat <<MSG

完了。Web タブで次を設定して Reload してください：
  Source code / Working directory : ${HOME}/blog
  Virtualenv                      : ${HOME}/blog/.venv
  Static files  /static/ → ${HOME}/blog/staticfiles
                /media/  → ${HOME}/blog-data/media
  WSGI file     : deploy/pythonanywhere_wsgi.py の中身を貼り付け
URL: https://${host}
MSG
