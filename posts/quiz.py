"""Serialize a post's questions for the client-side quiz."""


def quiz_payload(post) -> list[dict]:
    return [
        {
            "text": q.text,
            "explanation": q.explanation,
            "choices": [{"text": c.text, "correct": c.is_correct} for c in q.choices.all()],
        }
        for q in post.questions.prefetch_related("choices")
    ]
