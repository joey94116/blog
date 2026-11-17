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
