from django.test import TestCase, override_settings

from posts.tests.factories import make_post


class ThemeSwitchTests(TestCase):
    def test_default_is_classic(self):
        html = self.client.get("/").content.decode()
        self.assertIn('class="sidebar"', html)
        self.assertNotIn("magazine.css", html)

    @override_settings(SITE_THEME="magazine")
    def test_setting_picks_the_default(self):
        self.assertIn("magazine.css", self.client.get("/").content.decode())

    def test_query_param_switches_and_is_remembered(self):
        r = self.client.get("/?theme=magazine")
        self.assertEqual(r.cookies["site_theme"].value, "magazine")
        self.assertIn('class="mag-wordmark"', r.content.decode())
        # next request: no param, the cookie keeps it
        self.assertIn("magazine.css", self.client.get("/about/").content.decode())
        self.client.get("/?theme=classic")
        self.assertNotIn("magazine.css", self.client.get("/about/").content.decode())

    def test_unknown_theme_is_ignored(self):
        r = self.client.get("/?theme=neon")
        self.assertNotIn("site_theme", r.cookies)
        self.assertNotIn("magazine.css", r.content.decode())

    def test_every_page_renders_in_magazine(self):
        make_post(slug="p", status="published", title_ja="記事")
        self.client.cookies["site_theme"] = "magazine"
        for url in ("/", "/blog/", "/blog/c/life/", "/p/p/", "/about/", "/support/", "/search/", "/for/self/"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertIn('class="mag-bar"', r.content.decode(), url)
        self.assertContains(self.client.get("/nope/"), 'class="mag-bar"', status_code=404)

    def test_magazine_home_shows_latest_posts_and_ticker(self):
        make_post(slug="p", status="published", title_ja="新しい記事")
        self.client.cookies["site_theme"] = "magazine"
        html = self.client.get("/").content.decode()
        self.assertIn('class="mag-ticker"', html)
        self.assertIn('class="mcard"', html)
        self.assertIn("新しい記事", html)
        self.assertIn('href="/admin/"', html)  # 管理者 tile kept

    def test_language_menu_drops_theme_param(self):
        html = self.client.get("/about/?theme=magazine").content.decode()
        self.assertIn('<input type="hidden" name="next" value="/about/">', html)

    def test_footer_offers_the_switch(self):
        html = self.client.get("/").content.decode()
        self.assertIn('href="?theme=magazine"', html)


class ZineThemeTests(TestCase):
    """藍 (zine): its own frame, cards and home page."""

    def setUp(self):
        self.client.cookies["site_theme"] = "zine"

    def test_every_page_renders(self):
        make_post(slug="p", status="published", title_ja="記事")
        for url in ("/", "/blog/", "/blog/c/life/", "/p/p/", "/about/", "/support/", "/search/", "/for/self/"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            html = r.content.decode()
            self.assertIn('class="z-bar"', html, url)
            self.assertIn("zine.css", html, url)
            self.assertNotIn("magazine.css", html, url)
        self.assertContains(self.client.get("/nope/"), 'class="z-bar"', status_code=404)

    def test_home_has_entry_latest_and_no_ticker(self):
        make_post(slug="p", status="published", title_ja="新しい記事")
        html = self.client.get("/").content.decode()
        self.assertIn('class="z-people"', html)
        self.assertIn("新しい記事", html)
        self.assertNotIn("mag-ticker", html)
        self.assertIn('href="/admin/"', html)  # 管理者 moved to the footer

    def test_lists_use_rows(self):
        make_post(slug="p", status="published", title_ja="一覧の記事")
        self.assertIn('class="z-row', self.client.get("/blog/").content.decode())

    def test_theme_switch_is_offered_to_visitors(self):
        # Without it, a phone with 藍 saved in its cookie could never switch away.
        html = self.client.get("/").content.decode()
        self.assertIn('href="?theme=twilight"', html)

    def test_twilight_still_available(self):
        html = self.client.get("/?theme=twilight").content.decode()
        self.assertIn('data-palette="twilight"', html)
