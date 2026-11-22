from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from posts.models import Audience


class FillLabelTranslationsTests(TestCase):
    def run_command(self):
        out = StringIO()
        call_command("fill_label_translations", stdout=out)
        return out.getvalue()

    def test_matches_by_japanese_name_when_the_slug_differs(self):
        Audience.objects.all().delete()
        a = Audience.objects.create(slug="honnin", name_ja="本人", tagline_ja="いま悩んでいるあなたへ。")
        self.run_command()
        a.refresh_from_db()
        self.assertEqual((a.name_ko, a.name_zh_hant), ("당사자", "本人"))
        self.assertEqual(a.tagline_ko, "지금 고민하고 있는 당신에게.")

    def test_keeps_text_written_in_the_admin(self):
        Audience.objects.all().delete()
        a = Audience.objects.create(slug="parents", name_ja="保護者", name_ko="부모님")
        self.run_command()
        a.refresh_from_db()
        self.assertEqual(a.name_ko, "부모님")
        self.assertEqual(a.name_zh_hant, "家長")

    def test_unknown_rows_are_skipped(self):
        Audience.objects.create(slug="other", name_ja="その他")
        self.assertIn("skipped Audience 'other'", self.run_command())

    def test_economy_category_matched_by_japanese_name(self):
        from posts.models import Category
        c = Category.objects.create(slug="keizai", name_ja="経済")
        self.run_command()
        c.refresh_from_db()
        self.assertEqual((c.name_ko, c.name_zh_hant), ("경제", "經濟"))
