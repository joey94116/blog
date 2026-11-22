from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from posts.models import Post
from posts.tests.factories import make_post


class PostModelTests(TestCase):
    def test_published_excludes_drafts_and_future(self):
        now = timezone.now()
        a = make_post(slug="a", status="published", published_at=now - timedelta(days=1))
        make_post(slug="b", status="draft")
        make_post(slug="c", status="published", published_at=now + timedelta(days=1))
        self.assertEqual(list(Post.objects.published()), [a])

    def test_published_orders_newest_first(self):
        now = timezone.now()
        old = make_post(slug="old", status="published", published_at=now - timedelta(days=2))
        new = make_post(slug="new", status="published", published_at=now - timedelta(days=1))
        self.assertEqual(list(Post.objects.published()), [new, old])

    def test_publishing_fills_published_at(self):
        p = make_post(slug="d", status="published", published_at=None)
        self.assertIsNotNone(p.published_at)

    def test_draft_keeps_published_at_empty(self):
        self.assertIsNone(make_post(slug="e", status="draft").published_at)

    def test_body_html_is_sanitized(self):
        self.assertNotIn("<script", make_post(slug="f", body="<script>x</script>").body_html)

    def test_unicode_slug_allowed(self):
        make_post(slug="生活の工夫").full_clean()


class CategoryModelTests(TestCase):
    def test_initial_categories_exist_in_order(self):
        # Created by the data migration.
        from posts.models import Category
        self.assertEqual(list(Category.objects.values_list("slug", flat=True)),
                         ["study", "relationships", "life"])

    def test_post_requires_category(self):
        from django.db import IntegrityError
        with self.assertRaises(IntegrityError):
            Post.objects.create(title="t", summary="s", body="b", slug="nocat")

    def test_category_absolute_url(self):
        from posts.models import Category
        self.assertEqual(Category.objects.get(slug="life").get_absolute_url(), "/blog/c/life/")


class AudienceModelTests(TestCase):
    def test_initial_audiences_exist_in_order(self):
        from posts.models import Audience
        self.assertEqual(list(Audience.objects.values_list("slug", "name")), [
            ("self", "本人"), ("parents", "保護者"), ("friends", "友だち・同級生"), ("teachers", "先生")])

    def test_post_can_have_several_audiences_or_none(self):
        from posts.models import Audience
        p = make_post(slug="multi")
        self.assertEqual(p.audiences.count(), 0)
        p.audiences.set(Audience.objects.filter(slug__in=["parents", "teachers"]))
        self.assertEqual(sorted(p.audiences.values_list("slug", flat=True)), ["parents", "teachers"])

    def test_audience_absolute_url(self):
        from posts.models import Audience
        self.assertEqual(Audience.objects.get(slug="parents").get_absolute_url(), "/for/parents/")


class QuestionOrderTests(TestCase):
    def test_new_questions_are_numbered_after_existing_ones(self):
        from posts.models import Question
        from posts.tests.factories import make_post
        post = make_post(slug="q")
        a = Question.objects.create(post=post, text="一問目")
        b = Question.objects.create(post=post, text="二問目")
        c = Question.objects.create(post=post, text="三問目")
        self.assertEqual([a.order, b.order, c.order], [1, 2, 3])
        self.assertEqual(list(post.questions.values_list("text", flat=True)), ["一問目", "二問目", "三問目"])

    def test_each_post_counts_separately(self):
        from posts.models import Question
        from posts.tests.factories import make_post
        Question.objects.create(post=make_post(slug="a"), text="x")
        self.assertEqual(Question.objects.create(post=make_post(slug="b"), text="y").order, 1)
