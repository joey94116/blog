import io
import json
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from posts.tests.factories import audience, make_category, make_post


def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), "white").save(buf, "PNG")
    return buf.getvalue()


class ExportSiteTests(TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.media = self.tmp / "media"
        self.out = self.tmp / "dist"
        self.override = override_settings(MEDIA_ROOT=self.media)
        self.override.enable()
        now = timezone.now()
        life = make_category("life")
        for i in range(11):   # 11 posts -> category page 2 exists
            p = make_post(slug=f"p{i}", title=f"記事{i}", status="published",
                          category=life, published_at=now - timedelta(hours=i + 1))
            p.audiences.set([audience("parents")])
        cover = make_post(slug="生活の工夫", title="封面", status="published", category=life,
                          published_at=now - timedelta(minutes=5))
        cover.cover.save("c.png", SimpleUploadedFile("c.png", png_bytes()), save=True)
        make_post(slug="draft", title="下書き", status="draft", category=life)
        call_command("export_site", "--site-url", "https://demo.pages.dev", "--out", str(self.out),
                     stdout=io.StringIO())

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp)

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def test_core_pages_exported(self):
        for rel in ("index.html", "blog/index.html", "about/index.html", "search/index.html",
                    "blog/c/life/index.html", "blog/c/life/page/2/index.html",
                    "for/parents/index.html", "for/parents/c/life/index.html",
                    "for/parents/page/2/index.html", "for/self/index.html", "404.html"):
            self.assertTrue((self.out / rel).is_file(), rel)

    def test_posts_exported_with_unicode_paths_and_qr(self):
        self.assertIn("封面", self.read("p/生活の工夫/index.html"))
        self.assertTrue((self.out / "p/生活の工夫/qr.png").read_bytes().startswith(b"\x89PNG"))

    def test_drafts_not_exported(self):
        self.assertFalse((self.out / "p/draft").exists())
        self.assertNotIn("/p/draft/", self.read("search-index.json"))

    def test_links_use_site_url(self):
        html = self.read("p/p0/index.html")
        self.assertIn('<meta property="og:url" content="https://demo.pages.dev/p/p0/">', html)

    def test_search_index_and_404(self):
        entries = json.loads(self.read("search-index.json"))
        self.assertEqual(len(entries), 12)
        self.assertIn("ページが見つかりません", self.read("404.html"))

    def test_static_and_media_copied(self):
        self.assertTrue((self.out / "static/posts/style.css").is_file())
        self.assertTrue((self.out / "static/posts/quiz.js").is_file())
        self.assertTrue((self.out / "media/covers/c.png").is_file())
        self.assertFalse((self.out / "static/admin").exists())   # admin assets aren't public

    def test_rerun_replaces_old_files(self):
        stale = self.out / "p/gone/index.html"
        stale.parent.mkdir(parents=True)
        stale.write_text("old")
        call_command("export_site", "--site-url", "https://demo.pages.dev", "--out", str(self.out),
                     stdout=io.StringIO())
        self.assertFalse(stale.exists())

    def test_refuses_to_wipe_unrelated_directory(self):
        other = self.tmp / "important"
        other.mkdir()
        (other / "keep.txt").write_text("x")
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):
            call_command("export_site", "--site-url", "https://demo.pages.dev", "--out", str(other),
                         stdout=io.StringIO())
        self.assertTrue((other / "keep.txt").exists())
