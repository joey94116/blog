"""Serialize a post's questions for the client-side quiz."""


def _is_answerable(choices: list[dict]) -> bool:
    # Same rule the admin enforces: >= 2 choices, exactly one correct.
    # Questions added via the post page can exist without choices, and
    # shipping one would leave the reader stuck mid-quiz.
    return len(choices) >= 2 and sum(c["correct"] for c in choices) == 1


def quiz_payload(post) -> list[dict]:
    payload = []
    for q in post.questions.prefetch_related("choices"):
        choices = [{"text": c.text, "correct": c.is_correct} for c in q.choices.all()]
        if _is_answerable(choices):
            payload.append({"text": q.text, "explanation": q.explanation, "choices": choices})
    return payload
