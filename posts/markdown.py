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


# A list item line: "- x", "* x", "+ x", "1. x" or "1) x".
_LIST_ITEM = re.compile(r"^ {0,3}(?:[-*+]|\d{1,3}[.)])\s+\S")
_FENCE = re.compile(r"^ {0,3}(```|~~~)")
# "** 太字**" / "**太字 **": Markdown ignores bold whose markers touch a space
# on the inside, and writers (and Gemini) often leave one there.
_LOOSE_BOLD = re.compile(r"\*\*[ \t\u3000]*([^*\n]+?)[ \t\u3000]*\*\*")
_TRAILING_BR = re.compile(r"<br\s*/?>\s*(</(?:p|li|h2|h3)>)")
# "#EIEIクイズ" at the start of a line (or of a list item) is a hashtag, but
# Python-Markdown would make it a heading. A heading needs "# " with a space
# (as in CommonMark), so a # run touching text is escaped.
_LINE_HASHTAG = re.compile(r"^( {0,3}(?:(?:[-*+]|\d{1,3}[.)])\s+)*)(#+)(?=[^\s#])")
# "- 1. 手順": a bullet in front of a number (the editor's list button on lines
# that were already numbered). Markdown would nest a one-item numbered list in
# each bullet, so every step restarts at 1. Keep just the number.
_BULLET_NUMBER = re.compile(r"^( *)[-*+][ \t]+(\d{1,3}[.)][ \t])")


def _lists_may_follow_text(text: str) -> str:
    """Line-by-line fixes for what writers expect (outside code blocks):
    bold with a space just inside its markers ("** 太字**") is tightened, a
    hashtag at the start of a line stays a hashtag, "- 1. …" is a numbered item,
    and a list may start right after a line of text.

    Standard Markdown only starts a list after a blank line, so

        気をつけること
        - 短く話す

    renders the "- " literally. Writers don't expect that, so insert the blank
    line for them (outside code blocks and not inside a list already)."""
    out: list[str] = []
    in_fence = in_list = False
    for line in text.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
        elif not in_fence:
            if "**" in line and "`" not in line:   # leave code spans alone
                line = _LOOSE_BOLD.sub(r"**\1**", line)
            line = _BULLET_NUMBER.sub(r"\1\2", line)
            line = _LINE_HASHTAG.sub(lambda m: m.group(1) + "\\#" * len(m.group(2)), line)
            if not line.strip():
                in_list = False
            elif _LIST_ITEM.match(line):
                if not in_list and out and out[-1].strip():
                    out.append("")
                in_list = True
            elif in_list and not line[:1].isspace():
                # An unindented line after a list starts new text; Markdown
                # would otherwise glue it onto the last item ("lazy continuation").
                out.append("")
                in_list = False
        out.append(line)
    return "\n".join(out)


def render_markdown(text: str) -> str:
    # nl2br: a single line break stays a line break, as people type it.
    html = _normalize_headings(md.markdown(
        _lists_may_follow_text(text), extensions=["extra", "sane_lists", "nl2br"]))
    # nl2br also turns the break before a `{: .large }` line into a trailing <br>.
    html = _TRAILING_BR.sub(r"\1", html)
    return nh3.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=URL_SCHEMES,
        allowed_classes=ALLOWED_CLASSES,
    )
