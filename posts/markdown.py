"""Markdown → sanitized HTML."""

import re

import markdown as md
import nh3

ALLOWED_TAGS = {
    "p", "h2", "h3", "ul", "ol", "li", "strong", "em", "a", "blockquote",
    "code", "pre", "img", "hr", "br", "table", "thead", "tbody", "tr", "th", "td",
}
ALLOWED_ATTRIBUTES = {
    "a": {"href", "title"},
    "img": {"src", "alt", "title"},
}
URL_SCHEMES = {"http", "https", "mailto"}
# Paragraph sizes the admin editor's A+ / A− buttons write as `{: .large }`
# (attr_list, part of "extra"). Any other class is removed.
ALLOWED_CLASSES = {"p": {"large", "small"}}

# The page title is the only h1 and the design has three heading levels,
# so map Markdown's h1 → h2 and h4–h6 → h3 instead of letting the
# sanitizer strip the tag and leave bare text.
_HEADING_MAP = {"1": "2", "4": "3", "5": "3", "6": "3"}
_HEADING_TAG = re.compile(r"<(/?)h([1-6])(?:\s[^>]*)?>")


def _normalize_headings(html: str) -> str:
    return _HEADING_TAG.sub(lambda m: f"<{m[1]}h{_HEADING_MAP.get(m[2], m[2])}>", html)


def render_markdown(text: str) -> str:
    html = _normalize_headings(md.markdown(text, extensions=["extra", "sane_lists"]))
    return nh3.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=URL_SCHEMES,
        allowed_classes=ALLOWED_CLASSES,
    )
