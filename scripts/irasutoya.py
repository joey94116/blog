"""Search いらすとや and download the illustrations you pick.

Usage:
    python scripts/irasutoya.py search 寝坊          # list results (numbered)
    python scripts/irasutoya.py get 2 sidebar        # save result #2 of the last search
    python scripts/irasutoya.py get <image-url> 404  # or save by image URL

Saved to posts/static/posts/img/<name>.png. One request per command; this is
for picking a few illustrations by hand, not for bulk downloading.
Terms: https://www.irasutoya.com/p/terms.html (no redistribution of the images).
"""

import html
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "posts" / "static" / "posts" / "img"
LAST = ROOT / ".irasutoya_last.json"
SEARCH_URL = "https://www.irasutoya.com/search?q={q}"
USER_AGENT = "Mozilla/5.0 (personal blog illustration picker)"

_RESULT = re.compile(
    r"<a href='(?P<page>https://www\.irasutoya\.com/[^']+)'>\s*<script[^>]*>\s*"
    r'document\.write\(bp_thumbnail_resize\("(?P<image>[^"]+)","(?P<title>[^"]*)"\)\);',
)


def full_size(thumb_url: str) -> str:
    return re.sub(r"/s\d+(-c)?/", "/s800/", thumb_url, count=1)


def parse_results(page_html: str) -> list[dict]:
    return [
        {"title": html.unescape(m["title"]), "page": m["page"], "image": full_size(m["image"])}
        for m in _RESULT.finditer(page_html)
    ]


def _fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def search(keyword: str) -> None:
    url = SEARCH_URL.format(q=urllib.parse.quote(keyword))
    results = parse_results(_fetch(url).decode("utf-8", "replace"))
    if not results:
        print(f"見つかりませんでした: {keyword}  ({url})")
        return
    LAST.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    for i, r in enumerate(results, 1):
        print(f"{i:2}. {r['title']}\n    頁面: {r['page']}\n    圖片: {r['image']}")
    print(f"\n在瀏覽器打開「頁面」看圖，選好後執行: python scripts/irasutoya.py get <編號> <名稱>")


def get(which: str, name: str) -> None:
    if which.isdigit():
        if not LAST.exists():
            sys.exit("先執行 search。")
        results = json.loads(LAST.read_text(encoding="utf-8"))
        idx = int(which) - 1
        if not 0 <= idx < len(results):
            sys.exit(f"編號要在 1–{len(results)} 之間。")
        image_url = results[idx]["image"]
    else:
        image_url = which
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        sys.exit("名稱只能用英數字、- 和 _，例如 sidebar、cover-default、404")
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    dest = IMG_DIR / f"{name}.png"
    dest.write_bytes(_fetch(image_url))
    print(f"已儲存: {dest.relative_to(ROOT)}")


def main(argv: list[str]) -> None:
    if len(argv) >= 2 and argv[0] == "search":
        search(" ".join(argv[1:]))
    elif len(argv) == 3 and argv[0] == "get":
        get(argv[1], argv[2])
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
