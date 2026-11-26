from django.contrib.auth import get_user_model
from django.forms import inlineformset_factory
from django.test import TestCase, override_settings

from posts.admin import ChoiceInlineFormSet
from posts.models import Choice, Question
from posts.qr import share_url
from posts.tests.factories import make_post

FormSet = inlineformset_factory(
    Question, Choice, formset=ChoiceInlineFormSet, fields=["text_ja", "is_correct"], extra=0,
)


def formset_data(rows):
    """rows: list of (text, is_correct, delete)."""
    data = {
        "choices-TOTAL_FORMS": str(len(rows)),
        "choices-INITIAL_FORMS": "0",
        "choices-MIN_NUM_FORMS": "0",
        "choices-MAX_NUM_FORMS": "1000",
    }
    for i, (text, correct, delete) in enumerate(rows):
        data[f"choices-{i}-text_ja"] = text
        if correct:
            data[f"choices-{i}-is_correct"] = "on"
        if delete:
            data[f"choices-{i}-DELETE"] = "on"
    return data


class ChoiceFormSetTests(TestCase):
    def setUp(self):
        self.q = Question.objects.create(post=make_post(slug="x"), text="q")

    def is_valid(self, rows):
        return FormSet(formset_data(rows), instance=self.q, prefix="choices").is_valid()

    def test_zero_correct_rejected(self):
        self.assertFalse(self.is_valid([("A", False, False), ("B", False, False)]))

    def test_two_correct_rejected(self):
        self.assertFalse(self.is_valid([("A", True, False), ("B", True, False)]))

    def test_one_correct_accepted(self):
        self.assertTrue(self.is_valid([("A", True, False), ("B", False, False)]))

    def test_single_choice_rejected(self):
        self.assertFalse(self.is_valid([("A", True, False)]))

    def test_deleted_choices_ignored(self):
        self.assertFalse(self.is_valid([("A", True, True), ("B", False, False), ("C", False, False)]))


@override_settings(SITE_URL="https://example.com")
class PostAdminTests(TestCase):
    def test_change_page_shows_share_block(self):
        admin = get_user_model().objects.create_superuser("a", "a@example.com", "x")
        self.client.force_login(admin)
        post = make_post(slug="pub", status="published")
        r = self.client.get(f"/admin/posts/post/{post.pk}/change/")
        self.assertContains(r, share_url(post))
        self.assertContains(r, "qr.png?download=1")

    def test_add_page_has_no_share_block(self):
        admin = get_user_model().objects.create_superuser("a", "a@example.com", "x")
        self.client.force_login(admin)
        self.assertNotContains(self.client.get("/admin/posts/post/add/"), "qr.png")


@override_settings(SITE_URL="https://example.com")
class IncompleteQuestionWarningTests(TestCase):
    def test_change_page_warns_about_question_without_choices(self):
        admin = get_user_model().objects.create_superuser("a", "a@example.com", "x")
        self.client.force_login(admin)
        post = make_post(slug="pub", status="published")
        Question.objects.create(post=post, text="選択肢なし")
        r = self.client.get(f"/admin/posts/post/{post.pk}/change/")
        self.assertContains(r, "Some questions have no valid choices yet")


class CategoryAdminTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))

    def test_category_admin_lists_categories(self):
        self.assertContains(self.client.get("/admin/posts/category/"), "人間関係")

    def test_post_list_filterable_by_category(self):
        make_post(slug="x")
        self.assertContains(self.client.get("/admin/posts/post/"), "category__id__exact")


class AudienceAdminTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))

    def test_post_form_uses_audience_checkboxes(self):
        post = make_post(slug="x")
        html = self.client.get(f"/admin/posts/post/{post.pk}/change/").content.decode()
        self.assertRegex(html, r'<input type="checkbox" name="audiences"')

    def test_audience_admin_lists_audiences(self):
        self.assertContains(self.client.get("/admin/posts/audience/"), "友だち・同級生")


class MarkdownEditorTests(TestCase):
    URL = "/admin/posts/post/markdown-preview/"

    def test_change_form_loads_the_editor(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))
        html = self.client.get("/admin/posts/post/add/").content.decode()
        self.assertIn("easymde.min.js", html)
        self.assertIn(f'data-preview-url="{self.URL}"', html)

    def test_preview_renders_like_the_site(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))
        r = self.client.post(self.URL, {"text": "**太字**\n{: .large }\n\n<script>x</script>"})
        self.assertEqual(r.status_code, 200)
        self.assertIn('<p class="large"><strong>太字</strong></p>', r.json()["html"])
        self.assertNotIn("<script", r.json()["html"])

    def test_preview_is_staff_only(self):
        r = self.client.post(self.URL, {"text": "x"})
        self.assertEqual(r.status_code, 302)  # sent to the admin login

    def test_preview_rejects_get(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))
        self.assertEqual(self.client.get(self.URL).status_code, 405)


class QuestionFormFieldsTests(TestCase):
    """Authors write only the question and its choices: no order, no explanation."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))

    def test_question_page_has_no_order_or_explanation(self):
        html = self.client.get("/admin/posts/question/add/").content.decode()
        self.assertIn('name="text_ja"', html)
        self.assertNotIn('name="explanation_', html)
        self.assertNotIn('name="order"', html)

    def test_post_page_question_rows_have_no_explanation(self):
        html = self.client.get("/admin/posts/post/add/").content.decode()
        self.assertNotIn("-explanation_", html)
        self.assertNotIn('-order"', html)

    def test_quiz_hint_text_is_provided(self):
        import json, re
        make_post(slug="h", status="published")
        html = self.client.get("/p/h/?lang=zh-hant").content.decode()
        strings = json.loads(re.search(r'<script id="js-i18n" type="application/json">(.*?)</script>', html).group(1))
        self.assertEqual(strings["quiz_pick"], "選出正確的選項吧！")


class AddQuestionFromPostTests(TestCase):
    """Questions are added from their post: the post is filled in and locked,
    and saving returns to the post."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))
        self.post = make_post(slug="quiz")

    def data(self, **extra):
        return {"kind": "choice", "text_ja": "どれが正しい？",
                "choices-TOTAL_FORMS": "2", "choices-INITIAL_FORMS": "0",
                "choices-MIN_NUM_FORMS": "0", "choices-MAX_NUM_FORMS": "1000",
                "choices-0-text_ja": "正解", "choices-0-is_correct": "on",
                "choices-1-text_ja": "不正解", **extra}

    def test_post_page_has_the_add_button_and_no_empty_rows(self):
        html = self.client.get(f"/admin/posts/post/{self.post.pk}/change/").content.decode()
        self.assertIn(f'/admin/posts/question/add/?post={self.post.pk}', html)
        # No blank inline rows: questions need choices, which only the question page has.
        self.assertIn('name="questions-MAX_NUM_FORMS" value="0"', html)

    def test_post_is_prefilled_and_locked(self):
        html = self.client.get(f"/admin/posts/question/add/?post={self.post.pk}").content.decode()
        self.assertRegex(html, r'<select name="post"[^>]*disabled')
        self.assertIn(f'<option value="{self.post.pk}" selected>', html)

    def test_save_returns_to_the_post(self):
        r = self.client.post(f"/admin/posts/question/add/?post={self.post.pk}", self.data(_save="Save"))
        self.assertRedirects(r, f"/admin/posts/post/{self.post.pk}/change/#questions-group",
                             fetch_redirect_response=False)
        self.assertEqual(self.post.questions.get().choices.count(), 2)

    def test_save_and_add_another_keeps_the_post(self):
        r = self.client.post(f"/admin/posts/question/add/?post={self.post.pk}", self.data(_addanother="1"))
        self.assertRedirects(r, f"/admin/posts/question/add/?post={self.post.pk}", fetch_redirect_response=False)

    def test_post_page_lists_choices_with_the_answer(self):
        self.client.post(f"/admin/posts/question/add/?post={self.post.pk}", self.data(_save="Save"))
        html = self.client.get(f"/admin/posts/post/{self.post.pk}/change/").content.decode()
        self.assertIn("✔ 正解 / 不正解", html)

    def test_post_with_existing_questions_still_saves(self):
        self.client.post(f"/admin/posts/question/add/?post={self.post.pk}", self.data(_save="Save"))
        q = self.post.questions.get()
        r = self.client.post(f"/admin/posts/post/{self.post.pk}/change/", {
            "slug": "quiz", "category": self.post.category_id, "status": "draft",
            "title_ja": "題", "summary_ja": "概", "body_ja": "本文",
            "questions-TOTAL_FORMS": "1", "questions-INITIAL_FORMS": "1",
            "questions-MIN_NUM_FORMS": "0", "questions-MAX_NUM_FORMS": "0",
            "questions-0-id": str(q.pk), "questions-0-post": str(self.post.pk),
            "questions-0-text_ja": "書き直した問題", "_save": "Save"})
        self.assertEqual(r.status_code, 302, r.content.decode()[:300])
        q.refresh_from_db()
        self.assertEqual(q.text_ja, "書き直した問題")

    @override_settings(GEMINI_API_KEY="test-key")
    def test_translate_block_comes_after_the_choices(self):
        html = self.client.get(f"/admin/posts/question/add/?post={self.post.pk}").content.decode()
        self.assertLess(html.index('id="choices-group"'), html.index("data-translate-button"))

    @override_settings(GEMINI_API_KEY="test-key")
    def test_post_translate_block_comes_after_the_questions(self):
        html = self.client.get(f"/admin/posts/post/{self.post.pk}/change/").content.decode()
        self.assertLess(html.index('id="questions-group"'), html.index("data-translate-button"))

    def test_delete_button_removes_the_question_and_returns_to_the_post(self):
        self.client.post(f"/admin/posts/question/add/?post={self.post.pk}", self.data(_save="Save"))
        q = self.post.questions.get()
        html = self.client.get(f"/admin/posts/post/{self.post.pk}/change/").content.decode()
        self.assertIn(f'href="/admin/posts/question/{q.pk}/delete/">Delete this question</a>', html)
        self.assertNotIn('name="questions-0-DELETE"', html)   # no checkbox any more
        r = self.client.post(f"/admin/posts/question/{q.pk}/delete/", {"post": "yes"})
        self.assertRedirects(r, f"/admin/posts/post/{self.post.pk}/change/#questions-group",
                             fetch_redirect_response=False)
        self.assertFalse(self.post.questions.exists())

    @override_settings(GEMINI_API_KEY="test-key")
    def test_share_comes_after_translate(self):
        html = self.client.get(f"/admin/posts/post/{self.post.pk}/change/").content.decode()
        self.assertLess(html.index("data-translate-button"), html.index("<h2>Share</h2>"))

    def test_no_save_and_continue_button(self):
        for url in (f"/admin/posts/post/{self.post.pk}/change/", "/admin/posts/post/add/",
                    f"/admin/posts/question/add/?post={self.post.pk}", "/admin/posts/category/add/",
                    "/admin/posts/audience/add/"):
            html = self.client.get(url).content.decode()
            self.assertIn('name="_save"', html, url)
            self.assertNotIn('name="_continue"', html, url)
