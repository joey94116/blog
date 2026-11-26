"""Serialize a post's questions for the client-side quiz."""

from posts.models import Question


def _is_answerable(kind: str, choices: list[dict]) -> bool:
    # Same rules the admin enforces (ChoiceInlineFormSet). Questions added via
    # the post page can exist without choices, and shipping one would leave the
    # reader stuck mid-quiz.
    if kind == Question.Kind.ORDER:
        return len(choices) >= 2
    return len(choices) >= 2 and sum(c["correct"] for c in choices) == 1


def quiz_payload(post) -> list[dict]:
    payload = []
    for q in post.questions.prefetch_related("choices"):
        if q.kind == Question.Kind.ORDER:
            # The choices in their saved order *are* the answer; quiz.js shuffles them.
            choices = [{"text": c.text} for c in q.choices.all()]
        elif q.kind == Question.Kind.SCENARIO:
            choices = [{"text": c.text, "correct": c.is_correct, "reaction": c.reaction}
                       for c in q.choices.all()]
        else:
            choices = [{"text": c.text, "correct": c.is_correct} for c in q.choices.all()]
        if _is_answerable(q.kind, choices):
            payload.append({"kind": q.kind, "text": q.text, "explanation": q.explanation,
                            "choices": choices})
    return payload


def question_is_answerable(question) -> bool:
    """For the admin's warning about questions readers can't see yet."""
    choices = [{"correct": c.is_correct} for c in question.choices.all()]
    return _is_answerable(question.kind, choices)
