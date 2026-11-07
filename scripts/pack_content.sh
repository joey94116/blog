#!/usr/bin/env bash
# Pack posts, categories, audiences, quiz questions and cover images from the
# local Docker database into content.tar.gz (for pythonanywhere_setup.sh).
# Admin accounts are NOT included; create one on the server with createsuperuser.
set -euo pipefail
cd "$(dirname "$0")/.."
out="${1:-content.tar.gz}"
docker compose exec -T web sh -c '
  set -e
  tmp=$(mktemp -d)
  python manage.py dumpdata posts.category posts.audience posts.post posts.question posts.choice \
    --indent 1 -o "$tmp/content.json"
  if [ -d "$DATA_DIR/media" ]; then cp -r "$DATA_DIR/media" "$tmp/media"; fi
  tar -czf - -C "$tmp" .
  rm -rf "$tmp"
' > "$out"
echo "書き出しました: $out ($(du -h "$out" | cut -f1))"
