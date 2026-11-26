"""The "put in order" and "classroom scenario" quiz question types."""

import io
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from django.forms import inlineformset_factory

from posts.admin import ChoiceInlineFormSet
from posts.models import Choice, Question
from posts.quiz import quiz_payload
from posts.tests.factories import make_post
from posts.tests.test_admin import formset_data
from posts.translate import build_payload, translate_object


def add(post, kind, choices, text="Q"):
    q = Question.objects.create(post=post, kind=kind, text=text)
    for t, correct, reaction in choices:
        Choice.objects.create(question=q, text=t, is_correct=correct, reaction=reaction)
    return q


class PayloadTests(TestCase):
    def setUp(self):
        self.post = make_post(slug="p", status="published")

    def test_order_question_keeps_saved_order_and_needs_no_correct_answer(self):
        add(self.post, "order", [("1st", False, ""), ("2nd", False, ""), ("3rd", False, "")])
        [q] = quiz_payload(self.post)
        self.assertEqual(q["kind"], "order")
        self.assertEqual(q["choices"], [{"text": "1st"}, {"text": "2nd"}, {"text": "3rd"}])

    def test_order_question_needs_two_steps(self):
        add(self.post, "order", [("only", False, "")])
        self.assertEqual(quiz_payload(self.post), [])

    def test_scenario_question_carries_reactions(self):
        add(self.post, "scenario", [("Good", True, "Thanks!"), ("Bad", False, "...")])
        [q] = quiz_payload(self.post)
        self.assertEqual(q["kind"], "scenario")
        self.assertEqual(q["choices"][0], {"text": "Good", "correct": True, "reaction": "Thanks!"})

    def test_scenario_still_needs_one_correct_answer(self):
        add(self.post, "scenario", [("A", False, "x"), ("B", False, "y")])
        self.assertEqual(quiz_payload(self.post), [])

    def test_plain_questions_unchanged(self):
        add(self.post, "choice", [("A", True, ""), ("B", False, "")])
        [q] = quiz_payload(self.post)
        self.assertEqual(q["choices"], [{"text": "A", "correct": True}, {"text": "B", "correct": False}])

    def test_post_page_loads_the_student_picture(self):
        add(self.post, "scenario", [("Good", True, "Thanks!"), ("Bad", False, "...")])
        self.assertContains(self.client.get("/p/p/"), 'data-student-img="/static/posts/img/quiz-student.webp"')


class ChoiceValidationTests(TestCase):
    def is_valid(self, kind, rows):
        q = Question.objects.create(post=make_post(slug=f"x{Question.objects.count()}"), kind=kind, text="q")
        FormSet = inlineformset_factory(Question, Choice, formset=ChoiceInlineFormSet,
                                        fields=["text_ja", "is_correct"], extra=0)
        return FormSet(formset_data(rows), instance=q, prefix="choices").is_valid()

    def test_order_needs_no_correct_answer(self):
        self.assertTrue(self.is_valid("order", [("A", False, False), ("B", False, False)]))

    def test_order_still_needs_two_steps(self):
        self.assertFalse(self.is_valid("order", [("A", False, False)]))

    def test_scenario_needs_exactly_one_correct(self):
        self.assertFalse(self.is_valid("scenario", [("A", False, False), ("B", False, False)]))
        self.assertTrue(self.is_valid("scenario", [("A", True, False), ("B", False, False)]))


class QuestionAdminTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))

    def test_question_page_offers_the_types_and_reaction_column(self):
        html = self.client.get("/admin/posts/question/add/").content.decode()
        for kind in ("choice", "order", "scenario"):
            self.assertIn(f'value="{kind}"', html)
        self.assertIn('name="choices-0-reaction_ja"', html)
        self.assertIn("posts/admin/question_kind.js", html)

    def test_add_order_question_without_a_correct_answer(self):
        post = make_post(slug="p")
        data = {"post": post.pk, "kind": "order", "text_ja": "順番",
                **formset_data([("一", False, False), ("二", False, False)])}
        r = self.client.post(f"/admin/posts/question/add/?post={post.pk}", data)
        self.assertEqual(r.status_code, 302, r.content.decode()[:2000])
        q = Question.objects.get(text_ja="順番")
        self.assertEqual((q.kind, [c.text_ja for c in q.choices.all()]), ("order", ["一", "二"]))

    def test_post_page_summarises_an_order_question_as_steps(self):
        post = make_post(slug="p")
        add(post, "order", [("一", False, ""), ("二", False, "")])
        self.assertContains(self.client.get(f"/admin/posts/post/{post.pk}/change/"), "Put in order: 一 → 二")


@override_settings(GEMINI_API_KEY="test-key")
class ReactionTranslationTests(TestCase):
    def test_reactions_are_sent_and_written_back(self):
        post = make_post(slug="p")
        q = Question.objects.create(post=post, kind="scenario", text_ja="場面")
        good = Choice.objects.create(question=q, text_ja="良い", is_correct=True, reaction_ja="ありがとう")
        payload = build_payload(q, "ja")
        self.assertEqual(payload["choices"], [{"id": good.pk, "text": "良い", "reaction": "ありがとう"}])
        reply = {code: {"text": "S", "explanation": "",
                        "choices": [{"id": good.pk, "text": "G", "reaction": f"thanks-{code}"}]}
                 for code in ("ko", "zh-hant")}
        with mock.patch("posts.translate.call_gemini", return_value=reply):
            translate_object(q, "ja")
        good.refresh_from_db()
        self.assertEqual((good.reaction_ko, good.reaction_zh_hant), ("thanks-ko", "thanks-zh-hant"))
        # Both target languages are kept (each language used to overwrite the other's choices).
        self.assertEqual((good.text_ko, good.text_zh_hant), ("G", "G"))


class AddQuizExamplesTests(TestCase):
    def test_adds_three_questions_once(self):
        post = make_post(slug="teach")
        call_command("add_quiz_examples", "teach", stdout=io.StringIO())
        call_command("add_quiz_examples", "teach", stdout=io.StringIO())
        kinds = list(post.questions.values_list("kind", flat=True))
        self.assertEqual(kinds, ["order", "scenario", "scenario"])
        self.assertEqual(len(quiz_payload(post)), 3)   # all answerable

    def test_unknown_slug(self):
        with self.assertRaises(CommandError):
            call_command("add_quiz_examples", "nope", stdout=io.StringIO())
