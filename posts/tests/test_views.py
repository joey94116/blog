import json
import re
from datetime import timedelta
from html import unescape

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from posts.models import Choice, Question
from posts.qr import share_url
from posts.quiz import quiz_payload
from posts.tests.factories import make_post


def published(slug, **kw):
    kw.setdefault("published_at", timezone.now() - timedelta(hours=1))
    return make_post(slug=slug, status="published", **kw)


def add_question(post, text="問1", choices=(("A", True), ("B", False))):
    q = Question.objects.create(post=post, text=text, explanation="解説")
    for t, correct in choices:
        Choice.objects.create(question=q, text=t, is_correct=correct)
    return q


@override_settings(SITE_URL="https://example.com")
class ListViewTests(TestCase):
    def test_list_shows_only_published(self):
        published("pub", title="公開記事")
        make_post(slug="drf", title="下書き記事", status="draft")
        html = self.client.get("/blog/").content.decode()
        self.assertIn("公開記事", html)
        self.assertNotIn("下書き記事", html)

    def test_list_paginates_by_10(self):
        now = timezone.now()
        for i in range(11):
            published(f"p{i}", title=f"記事{i:02d}", published_at=now - timedelta(hours=i + 1))
        page1 = self.client.get("/blog/")
        page2 = self.client.get("/blog/?page=2")
        self.assertEqual(len(page1.context["page_obj"].object_list), 10)
        self.assertEqual(len(page2.context["page_obj"].object_list), 1)

    def test_list_bad_page_param(self):
        published("pub")
        for q in ("abc", "999"):
            self.assertEqual(self.client.get(f"/blog/?page={q}").status_code, 200)

    def test_list_empty_message(self):
        self.assertContains(self.client.get("/blog/"), "まだ記事がありません。")


@override_settings(SITE_URL="https://example.com")
class DetailViewTests(TestCase):
    def test_detail_published_200(self):
        published("pub", title="公開記事")
        self.assertContains(self.client.get("/p/pub/"), "公開記事")

    def test_detail_unicode_slug_200(self):
        published("生活の工夫")
        self.assertEqual(self.client.get("/p/生活の工夫/").status_code, 200)

    def test_detail_draft_404_for_anonymous(self):
        make_post(slug="drf", status="draft")
        self.assertEqual(self.client.get("/p/drf/").status_code, 404)

    def test_detail_draft_visible_to_staff(self):
        make_post(slug="drf", status="draft")
        staff = get_user_model().objects.create_user("s", password="x", is_staff=True)
        self.client.force_login(staff)
        self.assertContains(self.client.get("/p/drf/"), "下書きプレビュー")

    @override_settings(DEBUG=False)
    def test_detail_missing_404_uses_template(self):
        self.assertContains(self.client.get("/p/nope/"), "ページが見つかりません", status_code=404)

    def test_detail_og_tags(self):
        p = published("pub", title="記事タイトル", summary="記事の概要")
        html = self.client.get("/p/pub/").content.decode()
        self.assertIn('<meta property="og:title" content="記事タイトル">', html)
        self.assertIn('<meta property="og:description" content="記事の概要">', html)
        self.assertIn(f'<meta property="og:url" content="{share_url(p)}">', html)
        self.assertRegex(html, r'<meta property="og:image" content="https://example\.com/[^"]+">')

    def test_detail_without_questions_has_no_quiz(self):
        published("pub")
        self.assertNotContains(self.client.get("/p/pub/"), "data-quiz")

    def test_detail_quiz_json(self):
        p = published("pub")
        add_question(p)
        html = self.client.get("/p/pub/").content.decode()
        m = re.search(r'<script id="quiz-data" type="application/json">(.*?)</script>', html, re.S)
        self.assertIsNotNone(m)
        self.assertEqual(json.loads(unescape(m.group(1))), quiz_payload(p))
        self.assertEqual(
            quiz_payload(p),
            [{"text": "問1", "explanation": "解説", "choices": [
                {"text": "A", "correct": True}, {"text": "B", "correct": False}]}],
        )

    def test_quiz_json_escapes_script_tag(self):
        p = published("pub")
        add_question(p, text="</script><b>x")
        self.assertNotIn("</script><b>", self.client.get("/p/pub/").content.decode())


@override_settings(SITE_URL="https://example.com")
class QrViewTests(TestCase):
    def test_qr_returns_png(self):
        published("pub")
        r = self.client.get("/p/pub/qr.png")
        self.assertEqual(r["Content-Type"], "image/png")
        self.assertTrue(r.content.startswith(b"\x89PNG"))

    def test_qr_download_header(self):
        published("pub")
        r = self.client.get("/p/pub/qr.png?download=1")
        self.assertTrue(r["Content-Disposition"].startswith("attachment"))

    def test_qr_draft_404(self):
        make_post(slug="drf", status="draft")
        self.assertEqual(self.client.get("/p/drf/qr.png").status_code, 404)


class QuizPayloadTests(TestCase):
    def test_incomplete_questions_are_excluded(self):
        p = published("pub")
        add_question(p, text="ok")
        add_question(p, text="no choices", choices=())
        add_question(p, text="no correct", choices=(("A", False), ("B", False)))
        add_question(p, text="one choice", choices=(("A", True),))
        self.assertEqual([q["text"] for q in quiz_payload(p)], ["ok"])

    def test_quiz_hidden_when_all_questions_incomplete(self):
        p = published("pub")
        add_question(p, text="no choices", choices=())
        self.assertNotContains(self.client.get("/p/pub/"), "data-quiz")


class SidebarTests(TestCase):
    def test_sidebar_has_home_link_on_every_page(self):
        published("pub")
        for url in ("/", "/p/pub/"):
            html = self.client.get(url).content.decode()
            self.assertIn('<aside class="sidebar"', html, url)
            self.assertRegex(html, r'<a[^>]*href="/"[^>]*>ホーム</a>')

    def test_current_nav_item(self):
        published("pub")
        current = r'<a[^>]*href="{}"[^>]*aria-current="page"'
        self.assertRegex(self.client.get("/").content.decode(), current.format("/"))
        for url in ("/blog/", "/p/pub/"):
            html = self.client.get(url).content.decode()
            self.assertRegex(html, current.format("/blog/"), url)
            self.assertNotRegex(html, current.format("/"), url)

    def test_sidebar_has_blog_link(self):
        self.assertRegex(self.client.get("/").content.decode(), r'<a[^>]*href="/blog/"[^>]*>ブログ</a>')

    def test_card_without_cover_shows_placeholder(self):
        published("pub")
        self.assertContains(self.client.get("/blog/"), 'class="card-cover is-empty"')


class StaticAssetTests(TestCase):
    def test_stylesheet_url_is_cache_busted(self):
        self.assertRegex(self.client.get("/").content.decode(),
                         r'href="/static/posts/style\.css\?v=\d+"')

    def test_site_is_always_light_beige(self):
        from django.contrib.staticfiles import finders
        css = open(finders.find("posts/style.css"), encoding="utf-8").read()
        self.assertNotIn("prefers-color-scheme: dark", css)


class QuizDialogTests(TestCase):
    def test_quiz_renders_in_a_modal_dialog(self):
        p = published("pub")
        add_question(p)
        html = self.client.get("/p/pub/").content.decode()
        self.assertRegex(html, r'<dialog[^>]*class="quiz-dialog"')
        self.assertIn('data-quiz-close', html)


class ScriptCacheBustTests(TestCase):
    def test_quiz_script_url_is_cache_busted(self):
        p = published("pub")
        add_question(p)
        self.assertRegex(self.client.get("/p/pub/").content.decode(),
                         r'src="/static/posts/quiz\.js\?v=\d+"')


class SocialLinkTests(TestCase):
    @override_settings(INSTAGRAM_URL="https://ig.example/me", X_URL="https://x.example/me")
    def test_sidebar_shows_social_icons(self):
        html = self.client.get("/").content.decode()
        self.assertRegex(html, r'<a[^>]*href="https://ig\.example/me"[^>]*aria-label="Instagram"')
        self.assertRegex(html, r'<a[^>]*href="https://x\.example/me"[^>]*aria-label="X"')

    @override_settings(INSTAGRAM_URL="", X_URL="https://x.example/me")
    def test_empty_url_hides_icon(self):
        self.assertNotContains(self.client.get("/"), 'aria-label="Instagram"')


class HomeTests(TestCase):
    def test_home_shows_big_title(self):
        self.assertRegex(self.client.get("/").content.decode(), r'<h1 class="home-title">EIEI</h1>')

    def test_home_does_not_list_posts(self):
        published("pub", title="公開記事")
        self.assertNotContains(self.client.get("/"), "公開記事")


class FooterTests(TestCase):
    def test_footer_on_every_page(self):
        published("pub")
        year = timezone.now().year
        for url in ("/", "/blog/", "/p/pub/"):
            html = self.client.get(url).content.decode()
            self.assertIn('<footer class="site-footer">', html, url)
            self.assertIn(f"© {year} 暮らしの処方箋", html, url)
            self.assertRegex(html, r"イラスト：<a[^>]*>いらすとや</a>")
            self.assertRegex(html, r'<a[^>]*href="#top"[^>]*>ページの先頭へ')


class SearchTests(TestCase):
    def setUp(self):
        published("a", title="朝寝坊の対策", summary="s", body="b")
        published("b", title="t", summary="片づけのコツ", body="b")
        published("c", title="t2", summary="s", body="スマホ断ちの方法")
        make_post(slug="d", title="寝坊の下書き", status="draft")

    def slugs(self, q):
        return [p.slug for p in self.client.get("/blog/", {"q": q}).context["page_obj"]]

    def test_matches_title_summary_and_body(self):
        self.assertEqual(self.slugs("寝坊"), ["a"])
        self.assertEqual(self.slugs("片づけ"), ["b"])
        self.assertEqual(self.slugs("スマホ"), ["c"])

    def test_drafts_never_match(self):
        self.assertNotIn("d", self.slugs("下書き"))

    def test_empty_query_lists_everything(self):
        self.assertEqual(len(self.slugs("  ")), 3)

    def test_result_count_and_no_results_message(self):
        self.assertContains(self.client.get("/blog/", {"q": "寝坊"}), "検索結果：1件")
        self.assertContains(self.client.get("/blog/", {"q": "zzz"}), "に一致する記事はありません。")

    def test_pagination_keeps_query(self):
        for i in range(11):
            published(f"s{i}", title=f"寝坊{i}")
        self.assertContains(self.client.get("/blog/", {"q": "寝坊"}), "?q=%E5%AF%9D%E5%9D%8A&amp;page=2")

    def test_topbar_has_toggle_left_of_search(self):
        html = self.client.get("/").content.decode()
        top = html[html.index('class="topbar"'):html.index('class="site-main"')]
        self.assertLess(top.index("data-theme-toggle"), top.index('role="search"'))

    def test_search_form_present(self):
        self.assertRegex(self.client.get("/").content.decode(),
                         r'<form[^>]*role="search"[^>]*action="/blog/"')


class ThemeToggleTests(TestCase):
    def test_toggle_button_on_every_page(self):
        published("pub")
        for url in ("/", "/blog/", "/p/pub/"):
            self.assertRegex(self.client.get(url).content.decode(),
                             r'<button[^>]*data-theme-toggle', url)

    def test_saved_theme_applied_before_stylesheet(self):
        html = self.client.get("/").content.decode()
        # The inline script must run before the CSS loads to avoid a light flash.
        self.assertLess(html.index('localStorage.getItem("theme")'), html.index("style.css"))

    def test_dark_palette_is_opt_in_not_system(self):
        from django.contrib.staticfiles import finders
        css = open(finders.find("posts/style.css"), encoding="utf-8").read()
        self.assertIn(':root[data-theme="dark"]', css)
        self.assertNotIn("prefers-color-scheme: dark", css)
