"""Machine translation into the other site languages via Gemini.

The admin's "Translate" button (posts, questions, categories,
audiences) calls translate_object(). It sends the object's text in the
language being edited and *replaces* the other two languages with the
translation, so they always match the current source text.
A post brings its questions and choices along; a question brings its choices.
"""

import difflib
import json
import re
import socket
import time
import urllib.error
import urllib.request

from django.conf import settings

from posts.models import Audience, Category, Post, Question

# Site language code -> (field suffix, name used in the prompt)
LANGS = {
    "ja": ("ja", "Japanese"),
    "ko": ("ko", "Korean"),
    "zh-hant": ("zh_hant", "Traditional Chinese as written in Taiwan"),
}
# Translated fields of each model, and what the text is (tells Gemini the context).
FIELDS = {
    Post: ("title", "summary", "body"),
    Question: ("text", "explanation"),
    Category: ("name",),
    Audience: ("name", "tagline"),
}
DESCRIPTION = {
    Post: "a blog post (title, one-line summary, Markdown body) and its quiz questions with answer choices",
    Question: "one quiz question with its explanation and answer choices (a choice may have "
              "a \"reaction\": what a student says in reply)",
    Category: "a short category label shown in the site's navigation menu",
    Audience: "a short label naming who posts are written for, plus a one-line tagline addressed to them",
}
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

SYSTEM_PROMPT = """You translate text for a small website that gives practical, gentle advice \
to people with borderline intellectual functioning and to the parents, friends and teachers \
who support them. Readers include teenagers, so keep the tone warm and the wording plain.

You receive JSON holding {what}, written in {source}. Return ONLY a JSON object with one key \
per target language ({targets}), each holding the same structure as the input with every \
string translated. Rules:
- Keep every "id" value and the structure exactly as given.
- Text may be Markdown: keep all Markdown syntax, line breaks, URLs and image paths unchanged \
(including attribute lines such as "{{: .large }}"); translate only the human-readable text.
- Short labels stay short; match how such labels are normally written in the target language.
- Do not add, drop or explain content. An empty string stays empty."""

# What a Markdown repair may and may not do (shared by both prompts below).
MD_REPAIR_RULES = """Repair only the Markdown; never change, add, remove or reorder any words or \
punctuation, and copy quote marks exactly (add no backslash escapes). Fix things such as:
- unclosed or stray ** or * markers (close them where the emphasis clearly ends, otherwise remove them);
- spaces just inside emphasis markers ("** text**", "**text **" → "**text**");
- headings with no text (for example a line that is only "### "): remove them;
- a short standalone line that clearly names the section or list after it: make it a "## " \
heading ("### " if it sits under another heading);
- missing blank lines around headings, lists and horizontal rules; one consistent list marker ("- ")."""

# Added to SYSTEM_PROMPT for posts: repair the source body first, translate the repaired text.
FIX_PROMPT = """

Before translating, repair the Markdown of the input "body" and translate the repaired \
version. Also return the repaired body, in the original language, under the extra top-level \
key "source_body". """ + MD_REPAIR_RULES + """
If the body needs no repair, return it unchanged as "source_body"."""

# Second try, repair alone, when the combined request's repair touched the wording.
REPAIR_ONLY_PROMPT = """You repair Markdown for a small website. You receive JSON {{"body": ...}} \
written in {source}. Return ONLY {{"body": ...}} with the Markdown repaired. """ + MD_REPAIR_RULES + """
If it needs no repair, return it unchanged."""

# What is left of a text once Markdown syntax is removed; a repair must not change it.
_MD_LINE_MARKERS = re.compile(r"^\s*(?:#{1,6}\s*|[-*+]\s+|\d{1,3}[.)]\s+|>\s*)+", re.M)
_MD_RULE_OR_ATTR = re.compile(r"^\s*(?:(?:[-*_]\s*){3,}|\{:[^}]*\})\s*$", re.M)
_MD_INLINE = re.compile(r"[*_`~\\]")   # also backslash escapes
_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "„": '"', "＂": '"', "＇": "'"})


def _words_only(text: str) -> str:
    text = _MD_RULE_OR_ATTR.sub("", text)
    text = _MD_LINE_MARKERS.sub("", text)
    text = _MD_INLINE.sub("", text).translate(_QUOTES)
    return re.sub(r"\s+", "", text)


def _first_difference(original: str, changed: str) -> str:
    """A short "before → after" quote of where the wording differs."""
    a, b = _words_only(original), _words_only(changed)
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            return f"“…{a[max(0, i1 - 10):i2 + 10]}…” → “…{b[max(0, j1 - 10):j2 + 10]}…”"
    return ""


def repair_markdown(text: str, source: str) -> str | None:
    """Ask Gemini for the Markdown repair alone (used when the combined
    request's repair touched the wording)."""
    try:
        result = _ask_gemini(REPAIR_ONLY_PROMPT.format(source=LANGS[source][1]), {"body": text})
    except TranslationError:
        return None
    body = result.get("body")
    return body if isinstance(body, str) else None


class TranslationError(Exception):
    pass


# Gemini answers these when it is overloaded or rate-limiting; they usually
# clear within seconds, so they are retried (and then tried on the fallback model).
RETRYABLE = {429, 500, 503}
# When the main model is overloaded it can hang for ~60 s before saying 503, while
# the fallback answers in ~5 s. So: one short try on the main model, then the
# fallback (twice), all inside one deadline so the admin page never times out.
#   (model, seconds to wait first, seconds to allow for the request)
ATTEMPTS = (("main", 0, 20), ("fallback", 0, 30), ("fallback", 2, 30))
ATTEMPTS_WITHOUT_FALLBACK = (("main", 0, 25), ("main", 2, 30))
DEADLINE = 75  # seconds for the whole translation, retries included


class _Busy(Exception):
    def __init__(self, code):
        self.code = code


def _suffix(code: str) -> str:
    return LANGS[code][0]


def _text(obj, field: str, code: str) -> str:
    return getattr(obj, f"{field}_{_suffix(code)}") or ""


def _choices_payload(question, source: str) -> list:
    out = []
    for c in question.choices.all():
        if not _text(c, "text", source):
            continue
        item = {"id": c.pk, "text": _text(c, "text", source)}
        if _text(c, "reaction", source):   # scenario questions: the student's line
            item["reaction"] = _text(c, "reaction", source)
        out.append(item)
    return out


def build_payload(obj, source: str) -> dict:
    payload = {f: _text(obj, f, source) for f in FIELDS[type(obj)]}
    if isinstance(obj, Post):
        payload["questions"] = [
            {"id": q.pk, "text": _text(q, "text", source),
             "explanation": _text(q, "explanation", source),
             "choices": _choices_payload(q, source)}
            for q in obj.questions.prefetch_related("choices") if _text(q, "text", source)
        ]
    elif isinstance(obj, Question):
        payload["choices"] = _choices_payload(obj, source)
    return payload


def call_gemini(payload: dict, source: str, targets: list[str], what: str = DESCRIPTION[Post],
                fix_markdown: bool = False) -> dict:
    key = settings.GEMINI_API_KEY
    if not key:
        raise TranslationError("GEMINI_API_KEY is not set, so translation is unavailable.")
    system = SYSTEM_PROMPT.format(
        what=what,
        source=LANGS[source][1],
        targets=", ".join(f'"{t}" = {LANGS[t][1]}' for t in targets),
    ) + (FIX_PROMPT if fix_markdown else "")
    return _ask_gemini(system, payload)


def _ask_gemini(system: str, payload: dict) -> dict:
    """One JSON-in, JSON-out request, with retries and the fallback model."""
    key = settings.GEMINI_API_KEY
    if not key:
        raise TranslationError("GEMINI_API_KEY is not set, so translation is unavailable.")
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    fallback = settings.GEMINI_FALLBACK_MODEL
    if fallback and fallback != settings.GEMINI_MODEL:
        names, attempts = {"main": settings.GEMINI_MODEL, "fallback": fallback}, ATTEMPTS
    else:
        names, attempts = {"main": settings.GEMINI_MODEL}, ATTEMPTS_WITHOUT_FALLBACK
    data = None
    start = time.monotonic()
    for role, wait, allowed in attempts:
        left = DEADLINE - (time.monotonic() - start) - wait
        if left < 5:
            break
        time.sleep(wait)
        try:
            data = _post(names[role], body, key, timeout=min(allowed, left))
            break
        except _Busy:
            continue
    if data is None:
        raise TranslationError(
            "Gemini is overloaded right now (it said: busy / try again later). "
            "Your changes are saved; click Translate again in a minute.")

    try:
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        result = json.loads(text)
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise TranslationError("Gemini's reply was not the expected JSON; try again.") from e
    if not isinstance(result, dict):
        raise TranslationError("Gemini's reply was not the expected JSON; try again.")
    return result


def _post(model: str, body: dict, key: str, timeout: float = 30) -> dict:
    req = urllib.request.Request(
        ENDPOINT.format(model=model),
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)
    except (TimeoutError, socket.timeout) as e:
        raise _Busy("timeout") from e      # too slow: move on to the next attempt
    except urllib.error.HTTPError as e:
        if e.code in RETRYABLE:
            raise _Busy(e.code) from e
        detail = e.read().decode(errors="replace")[:300]
        raise TranslationError(f"Gemini returned HTTP {e.code}: {detail}") from e
    except urllib.error.URLError as e:
        if isinstance(e.reason, (TimeoutError, socket.timeout)):
            raise _Busy("timeout") from e
        raise TranslationError(f"Could not reach Gemini: {e}") from e


def _fill(obj, field: str, code: str, value, changed: set) -> int:
    """Overwrite one target field. An empty or missing value from Gemini
    leaves the field as it was rather than wiping it."""
    name = f"{field}_{_suffix(code)}"
    if isinstance(value, str) and value.strip():
        setattr(obj, name, value.strip())
        changed.add(name)
        return 1
    return 0


def apply_translations(obj, result: dict, targets: list[str]) -> int:
    """Write the translated strings over the target languages. Returns fields written."""
    filled = 0
    dirty: dict = {}  # model instance -> changed field names

    def fill(target, field, code, value):
        nonlocal filled
        filled += _fill(target, field, code, value, dirty.setdefault(target, set()))

    # One instance per choice for all languages: `dirty` is keyed by instance,
    # and two copies of the same row count as equal there, so a second copy's
    # changes would be saved from the first (which doesn't have them).
    choice_cache: dict = {}

    def fill_choices(question, choice_list, code):
        if question.pk not in choice_cache:
            choice_cache[question.pk] = {c.pk: c for c in question.choices.all()}
        by_id = choice_cache[question.pk]
        for cd in choice_list or []:
            if isinstance(cd, dict) and cd.get("id") in by_id:
                fill(by_id[cd["id"]], "text", code, cd.get("text"))
                fill(by_id[cd["id"]], "reaction", code, cd.get("reaction"))

    questions = {q.pk: q for q in obj.questions.prefetch_related("choices")} if isinstance(obj, Post) else {}
    for code in targets:
        tr = result.get(code)
        if not isinstance(tr, dict):
            continue
        for f in FIELDS[type(obj)]:
            fill(obj, f, code, tr.get(f))
        if isinstance(obj, Question):
            fill_choices(obj, tr.get("choices"), code)
        for qd in tr.get("questions") or []:
            if isinstance(qd, dict) and qd.get("id") in questions:
                q = questions[qd["id"]]
                fill(q, "text", code, qd.get("text"))
                fill(q, "explanation", code, qd.get("explanation"))
                fill_choices(q, qd.get("choices"), code)

    for target, fields in dirty.items():
        if fields:
            target.save(update_fields=sorted(fields))
    return filled


def detect_source(obj) -> str:
    """The language the text was written in: the one with the most fields
    filled, ties going to the one with the longest text."""
    fields = FIELDS[type(obj)]

    def score(code):
        texts = [_text(obj, f, code) for f in fields]
        return (sum(bool(t) for t in texts), max(len(t) for t in texts))
    best = max(LANGS, key=score)
    if score(best)[0] == 0:
        raise TranslationError("There is no text to translate in any language.")
    return best


def has_text(obj, source: str) -> bool:
    return source in LANGS and any(_text(obj, f, source) for f in FIELDS[type(obj)])


def translate_object(obj, source: str) -> tuple[int, list[str]]:
    """Translate `obj` (Post, Question, Category or Audience) from `source`
    into the other languages. Returns (fields filled, target language codes)."""
    if source not in LANGS:
        raise TranslationError(f"Unknown language: {source}")
    payload = build_payload(obj, source)
    if not any(payload[f] for f in FIELDS[type(obj)]):
        raise TranslationError(f"There is no {LANGS[source][1]} text to translate.")
    targets = [c for c in LANGS if c != source]
    fix = isinstance(obj, Post) and bool(payload.get("body"))
    result = call_gemini(payload, source, targets, DESCRIPTION[type(obj)], fix_markdown=fix)
    obj.markdown_fix = _apply_markdown_fix(obj, source, result.get("source_body")) if fix else None
    return apply_translations(obj, result, targets), targets


def _apply_markdown_fix(post, source: str, fixed) -> str | None:
    """Save Gemini's repaired source body if only Markdown changed.
    Returns "fixed", "rejected" (the wording changed, so it was not used) or None.
    A rejected repair is asked for once more on its own before giving up; the
    spot that changed is kept in post.markdown_fix_diff for the admin message."""
    name = f"body_{_suffix(source)}"
    original = getattr(post, name) or ""
    post.markdown_fix_diff = ""
    if not isinstance(fixed, str) or not fixed.strip():
        return None
    if _words_only(fixed) != _words_only(original):
        retry = repair_markdown(original, source)
        if retry is None or _words_only(retry) != _words_only(original):
            post.markdown_fix_diff = _first_difference(original, retry if retry else fixed)
            return "rejected"
        fixed = retry
    fixed = fixed.strip()
    if fixed == original.strip().replace("\r\n", "\n"):
        return None
    setattr(post, name, fixed)
    post.save(update_fields=[name])
    return "fixed"
