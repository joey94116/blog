"""Machine translation of a post into the other site languages via Gemini.

The admin's "Save & translate from …" buttons call translate_post(). It sends
the post's text in one language and fills only the *empty* fields of the
other languages, so anything a person already wrote is never overwritten.
"""

import json
import time
import urllib.error
import urllib.request

from django.conf import settings

# Site language code -> (field suffix, name used in the prompt)
LANGS = {
    "ja": ("ja", "Japanese"),
    "ko": ("ko", "Korean"),
    "zh-hant": ("zh_hant", "Traditional Chinese as written in Taiwan"),
}
POST_FIELDS = ("title", "summary", "body")
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

SYSTEM_PROMPT = """You translate posts for a small website that gives practical, gentle advice \
to people with borderline intellectual functioning and to the parents, friends and teachers \
who support them. Readers include teenagers, so keep the tone warm and the wording plain.

You receive JSON with the post in {source}. Return ONLY a JSON object with one key per \
target language ({targets}), each holding the same structure as the input with every string \
translated. Rules:
- Keep every "id" value and the structure exactly as given.
- The body is Markdown: keep all Markdown syntax, line breaks, URLs and image paths unchanged; \
translate only the human-readable text.
- Do not add, drop or explain content. An empty string stays empty."""


class TranslationError(Exception):
    pass


# Gemini answers these when it is overloaded or rate-limiting; they usually
# clear within seconds, so they are retried (and then tried on the fallback model).
RETRYABLE = {429, 500, 503}
RETRY_WAITS = (3, 8)  # seconds to wait before the 2nd and 3rd attempt on a model


class _Busy(Exception):
    def __init__(self, code):
        self.code = code


def _suffix(code: str) -> str:
    return LANGS[code][0]


def _text(obj, field: str, code: str) -> str:
    return getattr(obj, f"{field}_{_suffix(code)}") or ""


def build_payload(post, source: str) -> dict:
    questions = []
    for q in post.questions.prefetch_related("choices"):
        if not _text(q, "text", source):
            continue
        questions.append({
            "id": q.pk,
            "text": _text(q, "text", source),
            "explanation": _text(q, "explanation", source),
            "choices": [{"id": c.pk, "text": _text(c, "text", source)}
                        for c in q.choices.all() if _text(c, "text", source)],
        })
    payload = {f: _text(post, f, source) for f in POST_FIELDS}
    payload["questions"] = questions
    return payload


def call_gemini(payload: dict, source: str, targets: list[str]) -> dict:
    key = settings.GEMINI_API_KEY
    if not key:
        raise TranslationError("GEMINI_API_KEY is not set, so translation is unavailable.")
    system = SYSTEM_PROMPT.format(
        source=LANGS[source][1],
        targets=", ".join(f'"{t}" = {LANGS[t][1]}' for t in targets),
    )
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    models = [settings.GEMINI_MODEL]
    if settings.GEMINI_FALLBACK_MODEL and settings.GEMINI_FALLBACK_MODEL not in models:
        models.append(settings.GEMINI_FALLBACK_MODEL)
    data = None
    for model in models:
        for wait in (0, *RETRY_WAITS):
            time.sleep(wait)
            try:
                data = _post(model, body, key)
                break
            except _Busy:
                continue
        if data is not None:
            break
    if data is None:
        raise TranslationError(
            "Gemini is overloaded right now (it said: busy / try again later). "
            "Your post is saved; click Save & translate again in a minute.")

    try:
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        result = json.loads(text)
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise TranslationError("Gemini's reply was not the expected JSON; try again.") from e
    if not isinstance(result, dict):
        raise TranslationError("Gemini's reply was not the expected JSON; try again.")
    return result


def _post(model: str, body: dict, key: str) -> dict:
    req = urllib.request.Request(
        ENDPOINT.format(model=model),
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        if e.code in RETRYABLE:
            raise _Busy(e.code) from e
        detail = e.read().decode(errors="replace")[:300]
        raise TranslationError(f"Gemini returned HTTP {e.code}: {detail}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise TranslationError(f"Could not reach Gemini: {e}") from e


def _fill(obj, field: str, code: str, value, changed: set) -> int:
    name = f"{field}_{_suffix(code)}"
    if isinstance(value, str) and value.strip() and not getattr(obj, name):
        setattr(obj, name, value.strip())
        changed.add(name)
        return 1
    return 0


def apply_translations(post, result: dict, targets: list[str]) -> int:
    """Write translated strings into empty fields only. Returns fields filled."""
    filled = 0
    questions = {q.pk: q for q in post.questions.prefetch_related("choices")}
    choices = {c.pk: c for q in questions.values() for c in q.choices.all()}
    dirty: dict = {}  # obj -> changed field names

    def fill(obj, field, code, value):
        nonlocal filled
        filled += _fill(obj, field, code, value, dirty.setdefault(obj, set()))

    for code in targets:
        tr = result.get(code)
        if not isinstance(tr, dict):
            continue
        for f in POST_FIELDS:
            fill(post, f, code, tr.get(f))
        for qd in tr.get("questions") or []:
            if not isinstance(qd, dict) or qd.get("id") not in questions:
                continue
            q = questions[qd["id"]]
            fill(q, "text", code, qd.get("text"))
            fill(q, "explanation", code, qd.get("explanation"))
            for cd in qd.get("choices") or []:
                if isinstance(cd, dict) and cd.get("id") in choices:
                    fill(choices[cd["id"]], "text", code, cd.get("text"))

    for obj, fields in dirty.items():
        if fields:
            obj.save(update_fields=sorted(fields))
    return filled


def detect_source(post) -> str:
    """The language the post was written in: the one with the most of
    title/summary/body filled, ties going to the longer body."""
    def score(code):
        return (sum(bool(_text(post, f, code)) for f in POST_FIELDS), len(_text(post, "body", code)))
    best = max(LANGS, key=score)
    if score(best)[0] == 0:
        raise TranslationError("The title, summary and body are empty in every language.")
    return best


def translate_post(post, source: str) -> tuple[int, list[str]]:
    """Translate `post` from `source` into the other languages.
    Returns (number of fields filled, target language codes)."""
    if source not in LANGS:
        raise TranslationError(f"Unknown language: {source}")
    payload = build_payload(post, source)
    if not any(payload[f] for f in POST_FIELDS):
        raise TranslationError(f"The {LANGS[source][1]} title, summary and body are all empty.")
    targets = [c for c in LANGS if c != source]
    return apply_translations(post, call_gemini(payload, source, targets), targets), targets
