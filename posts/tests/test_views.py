from django.conf import settings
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
from posts.tests.factories import audience, make_category, make_post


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
        page1 = self.client.get("/blog/c/life/")
        page2 = self.client.get("/blog/c/life/page/2/")
        self.assertEqual(len(page1.context["page_obj"].object_list), 10)
        self.assertEqual(len(page2.context["page_obj"].object_list), 1)

    def test_out_of_range_page_404(self):
        published("pub")
        self.assertEqual(self.client.get("/blog/c/life/page/9/").status_code, 404)
        self.assertEqual(self.client.get("/blog/c/life/page/1/").status_code, 404)  # page 1 is the bare URL

    def test_pager_links_are_paths(self):
        now = timezone.now()
        for i in range(11):
            published(f"p{i}", published_at=now - timedelta(hours=i + 1))
        self.assertContains(self.client.get("/blog/c/life/"), 'href="/blog/c/life/page/2/"')
        self.assertContains(self.client.get("/blog/c/life/page/2/"), 'href="/blog/c/life/"')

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
            [{"kind": "choice", "text": "問1", "explanation": "解説", "choices": [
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

    @override_settings(GITHUB_URL="https://github.example/me/blog")
    def test_github_icon_sits_with_the_other_social_icons(self):
        for theme in ("classic", "magazine", "zine"):
            with self.subTest(theme=theme):
                html = self.client.get(f"/?theme={theme}").content.decode()
                social = html[html.index('<ul class="social">'):]
                social = social[:social.index("</ul>")]
                self.assertRegex(social, r'<a[^>]*href="https://github\.example/me/blog"[^>]*aria-label="GitHub"')

    @override_settings(INSTAGRAM_URL="", X_URL="", GITHUB_URL="https://github.example/me/blog")
    def test_github_alone_still_shows_the_icon_row(self):
        self.assertContains(self.client.get("/"), 'aria-label="GitHub"')

    @override_settings(GITHUB_URL="")
    def test_empty_github_url_hides_icon(self):
        self.assertNotContains(self.client.get("/"), 'aria-label="GitHub"')


class HomeTests(TestCase):
    def test_home_shows_big_title(self):
        self.assertRegex(self.client.get("/").content.decode(), r'<h1 class="home-title">[^<]+</h1>')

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
            self.assertIn(f"© {year} {settings.SITE_NAME}", html, url)
            self.assertRegex(html, r"イラスト：<a[^>]*>いらすとや</a>")
            self.assertRegex(html, r'<a[^>]*href="#top"[^>]*>ページの先頭へ')


class SearchTests(TestCase):
    """Search runs in the browser against /search-index.json, so it works
    on a static host. These tests pin the index and the page shell."""

    def setUp(self):
        published("a", title="朝寝坊の対策", summary="s", body="b")
        published("b", title="t", summary="片づけのコツ", body="**太字**の本文")
        make_post(slug="d", title="寝坊の下書き", status="draft")

    def index(self):
        r = self.client.get("/search-index.json")
        self.assertEqual(r["Content-Type"], "application/json")
        return r.json()

    def test_index_has_published_posts_only(self):
        self.assertEqual(sorted(e["url"] for e in self.index()), ["/p/a/", "/p/b/"])

    def test_index_entry_fields(self):
        e = next(e for e in self.index() if e["url"] == "/p/b/")
        self.assertEqual(e["title"], "t")
        self.assertEqual(e["summary"], "片づけのコツ")
        self.assertEqual(e["category"], "生活")
        self.assertIn("太字の本文", e["text"])      # Markdown stripped to plain text
        self.assertNotIn("**", e["text"])
        for key in ("date", "cover", "audiences"):
            self.assertIn(key, e)

    def test_search_page_loads_script_and_index(self):
        html = self.client.get("/search/").content.decode()
        self.assertIn('data-search-results', html)
        self.assertRegex(html, r'src="/static/posts/search\.js\?v=\d+"')

    def test_topbar_shows_group_name_first(self):
        html = self.client.get("/").content.decode()
        top = html[html.index('class="topbar"'):html.index('class="site-main"')]
        self.assertIn(f'<a class="topbar-group" href="/">{settings.GROUP_NAME}</a>', top)
        self.assertLess(top.index("topbar-group"), top.index("data-lang-toggle"))
        self.assertLess(top.index("data-lang-toggle"), top.index("data-theme-toggle"))

    def test_topbar_has_toggle_left_of_search(self):
        html = self.client.get("/").content.decode()
        top = html[html.index('class="topbar"'):html.index('class="site-main"')]
        self.assertLess(top.index("data-theme-toggle"), top.index('role="search"'))

    def test_search_form_present(self):
        self.assertRegex(self.client.get("/").content.decode(),
                         r'<form[^>]*role="search"[^>]*action="/search/"')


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


class CategoryViewTests(TestCase):
    def setUp(self):
        self.study = make_category("study")
        self.rel = make_category("relationships")
        self.life = make_category("life")

    def test_blog_groups_posts_by_category(self):
        published("s1", title="勉強の記事", category=self.study)
        published("l1", title="生活の記事", category=self.life)
        r = self.client.get("/blog/")
        names = [sec["category"].slug for sec in r.context["sections"]]
        self.assertEqual(names, ["study", "life"])   # empty 人間関係 is skipped
        html = r.content.decode()
        self.assertLess(html.index("勉強の記事"), html.index("生活の記事"))

    def test_section_shows_latest_three_and_more_link(self):
        now = timezone.now()
        for i in range(5):
            published(f"l{i}", title=f"生活{i}", category=self.life, published_at=now - timedelta(hours=i + 1))
        r = self.client.get("/blog/")
        sec = r.context["sections"][0]
        self.assertEqual([p.slug for p in sec["posts"]], ["l0", "l1", "l2"])
        self.assertEqual(sec["count"], 5)
        self.assertContains(r, 'href="/blog/c/life/"')

    def test_category_page_lists_only_that_category(self):
        published("s1", title="勉強の記事", category=self.study)
        published("l1", title="生活の記事", category=self.life)
        r = self.client.get("/blog/c/study/")
        self.assertContains(r, "勉強の記事")
        self.assertNotContains(r, "生活の記事")

    def test_category_page_excludes_drafts(self):
        make_post(slug="d", title="下書き", status="draft", category=self.life)
        self.assertNotContains(self.client.get("/blog/c/life/"), "下書き")

    def test_unknown_category_404(self):
        self.assertEqual(self.client.get("/blog/c/nope/").status_code, 404)

    def test_tabs_mark_current(self):
        html = self.client.get("/blog/c/life/").content.decode()
        self.assertRegex(html, r'<a[^>]*href="/blog/c/life/"[^>]*aria-current="page"[^>]*>生活</a>')
        html = self.client.get("/blog/").content.decode()
        self.assertRegex(html, r'<a[^>]*href="/blog/"[^>]*aria-current="page"[^>]*>すべて</a>')

    def test_sidebar_lists_categories_with_counts(self):
        published("l1", category=self.life)
        published("l2", category=self.life)
        html = self.client.get("/").content.decode()
        self.assertRegex(html, r'href="/blog/c/life/"[^>]*>生活<span class="count">2</span>')
        self.assertRegex(html, r'href="/blog/c/study/"[^>]*>学業<span class="count">0</span>')

    def test_sidebar_categories_query_is_explicitly_ordered(self):
        # Django drops Meta.ordering from GROUP BY queries, and SQLite's row
        # order then varies, so the annotated query must order explicitly.
        from django.test import RequestFactory
        from posts.context_processors import site
        sql = str(site(RequestFactory().get("/"))["CATEGORIES"].query)
        self.assertIn('ORDER BY "posts_category"."order"', sql)

    def test_card_and_article_show_category(self):
        published("l1", category=self.life)
        self.assertContains(self.client.get("/blog/c/life/"), '<span class="card-category">生活</span>')
        self.assertRegex(self.client.get("/p/l1/").content.decode(),
                         r'<a class="article-category" href="/blog/c/life/">生活</a>')


class AudienceViewTests(TestCase):
    def setUp(self):
        self.life = make_category("life")
        self.study = make_category("study")

    def post_for(self, slug, audiences, category=None, **kw):
        p = published(slug, category=category or self.life, **kw)
        p.audiences.set([audience(a) for a in audiences])
        return p

    def test_audience_page_lists_only_tagged_posts(self):
        self.post_for("a", ["parents"], title="保護者向け")
        self.post_for("b", ["self"], title="本人向け")
        r = self.client.get("/for/parents/")
        self.assertContains(r, "保護者向け")
        self.assertNotContains(r, "本人向け")
        self.assertContains(r, "子どもを支えるあなたへ。")

    def test_post_with_several_audiences_shows_in_each(self):
        self.post_for("a", ["parents", "teachers"], title="両方向け")
        self.assertContains(self.client.get("/for/parents/"), "両方向け")
        self.assertContains(self.client.get("/for/teachers/"), "両方向け")

    def test_audience_and_category_combined(self):
        self.post_for("a", ["parents"], title="保護者の生活", category=self.life)
        self.post_for("b", ["parents"], title="保護者の学業", category=self.study)
        r = self.client.get("/for/parents/c/study/")
        self.assertContains(r, "保護者の学業")
        self.assertNotContains(r, "保護者の生活")
        self.assertRegex(r.content.decode(), r'<a[^>]*href="/for/parents/c/study/"[^>]*aria-current="page"')

    def test_audience_page_excludes_drafts(self):
        p = make_post(slug="d", title="下書き", status="draft")
        p.audiences.set([audience("parents")])
        self.assertNotContains(self.client.get("/for/parents/"), "下書き")

    def test_unknown_audience_404(self):
        self.assertEqual(self.client.get("/for/nobody/").status_code, 404)

    def test_card_and_article_show_audience_tags(self):
        self.post_for("a", ["parents", "teachers"])
        card = self.client.get("/blog/c/life/").content.decode()
        self.assertIn('<span class="audience-tag">保護者</span>', card)
        article = self.client.get("/p/a/").content.decode()
        self.assertRegex(article, r'<a class="audience-tag" href="/for/teachers/">先生</a>')


class HomeEntryTests(TestCase):
    def test_home_has_four_audience_tiles_with_counts(self):
        p = published("a", category=make_category("life"))
        p.audiences.set([audience("self")])
        html = self.client.get("/").content.decode()
        self.assertEqual(html.count('class="entry-tile"'), 5)   # 4 audiences + 管理者
        self.assertRegex(html, r'href="/for/self/"')
        self.assertIn('<span class="entry-count">記事 1</span>', html)

    def test_admin_tile_links_to_admin(self):
        html = self.client.get("/").content.decode()
        self.assertIn('href="/admin/"', html)
        self.assertIn("posts/img/boss.png", html)

    def test_about_block_sits_between_banner_and_tiles(self):
        page = self.client.get("/").content.decode()
        html = page[page.index('class="site-main"'):]   # the sidebar also links to it
        self.assertLess(html.index('class="home-title"'), html.index('class="about-entry"'))
        self.assertLess(html.index('class="about-entry"'), html.index('class="entry-tile"'))


class AboutPageTests(TestCase):
    def test_about_page_sections(self):
        r = self.client.get("/about/")
        for heading in ("境界知能の主な特徴", "このサイトについて", "運営者"):
            self.assertContains(r, heading)

    def test_iq_chart_and_source_follow_the_distribution_table(self):
        html = self.client.get("/about/").content.decode()
        table = html.index('class="support-table"')
        chart = html.index("posts/img/iq-distribution.png")
        source = html.index("https://www.meiji.ac.jp/mhc/qfki0t00000bg5nr.html")
        self.assertLess(table, chart)
        self.assertLess(chart, source)
        self.assertLess(source, html.index('id="features"'))

    def test_support_page(self):
        r = self.client.get("/support/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, '<h1 class="article-title">各国の支援制度</h1>', html=True)
        for anchor in ("taiwan", "korea", "japan"):
            self.assertContains(r, f'id="{anchor}"')

    def test_sidebar_nests_countries_under_support(self):
        html = self.client.get("/").content.decode()
        for anchor in ("taiwan", "korea", "japan"):
            self.assertIn(f'href="/support/#{anchor}"', html)

    def test_support_links_follow_about(self):
        page = self.client.get("/").content.decode()
        main = page[page.index('class="site-main"'):]
        self.assertLess(main.index('href="/about/"'), main.index('href="/support/"'))
        side = page[:page.index('class="site-main"')]
        self.assertLess(side.index('href="/about/"'), side.index('href="/support/"'))

    def test_sidebar_links_to_about(self):
        self.assertRegex(self.client.get("/").content.decode(),
                         r'<a[^>]*href="/about/"[^>]*>境界知能とは？</a>')


class EntryTileImageTests(TestCase):
    def test_each_tile_shows_its_illustration(self):
        html = self.client.get("/").content.decode()
        for name in ("struggle-sample", "parent-sample", "student-sample", "teacher-sample"):
            self.assertRegex(html, rf'<img class="entry-image" src="/static/posts/img/{name}\.png"')


class MissingCoverPlaceholderTests(TestCase):
    """A post without a cover can be published; every place that would show the
    picture says that one is needed instead."""

    def setUp(self):
        published("nocover", title="画像なし")

    def test_post_page_says_a_picture_is_needed(self):
        self.assertContains(self.client.get("/p/nocover/"), 'class="article-cover is-missing"')

    def test_zine_lists_and_home_say_so_too(self):
        self.client.cookies["site_theme"] = "zine"
        for url in ("/", "/blog/"):
            self.assertContains(self.client.get(url), "画像が必要です", msg_prefix=url)

    def test_translated(self):
        self.assertContains(self.client.get("/p/nocover/?lang=zh-hant"), "需要圖片")
