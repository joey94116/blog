from django.core.management import call_command
from django.test import TestCase

from posts.models import Post


class SeedSampleTests(TestCase):
    def test_seed_creates_published_post_with_3_questions(self):
        call_command("seed_sample", verbosity=0)
        p = Post.objects.published().get(slug="sample")
        self.assertEqual(p.questions.count(), 3)
        for q in p.questions.all():
            self.assertEqual(q.choices.filter(is_correct=True).count(), 1)

    def test_seed_is_idempotent(self):
        call_command("seed_sample", verbosity=0)
        call_command("seed_sample", verbosity=0)
        self.assertEqual(Post.objects.filter(slug="sample").count(), 1)
