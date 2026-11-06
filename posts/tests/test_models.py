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
