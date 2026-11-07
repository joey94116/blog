#!/usr/bin/env bash
# Export the public site from the local (Docker) database and push it, so
# Cloudflare Pages redeploys. Usage:
#   scripts/publish.sh https://<project>.pages.dev
# or set PUBLIC_SITE_URL in .env and run scripts/publish.sh
set -euo pipefail
cd "$(dirname "$0")/.."

url="${1:-}"
if [[ -z "$url" && -f .env ]]; then
  url="$(sed -n 's/^PUBLIC_SITE_URL=//p' .env | tail -1)"
fi
if [[ -z "$url" ]]; then
  echo "公開 URL を指定してください: scripts/publish.sh https://<project>.pages.dev" >&2
  exit 1
fi

docker compose exec -T web python manage.py export_site --site-url "$url" --out /app/dist
git add dist
if git diff --cached --quiet -- dist; then
  echo "変更はありません。"
  exit 0
fi
git commit -m "publish: export site for $url" -- dist
git push
echo "push しました。Cloudflare Pages が数十秒で再デプロイします: $url"
