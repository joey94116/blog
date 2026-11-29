"""The お知らせ (notice board) popup."""

from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from posts.models import Notice
from posts.translate import translate_object


def notice(**kw):
    kw.setdefault("title", "お知らせ1")
    return Notice.objects.create(**kw)


class CurrentNoticeTests(TestCase):
    def test_active_notice_without_dates_is_shown(self):
        n = notice()
        self.assertEqual(list(Notice.objects.current()), [n])

    def test_switched_off_future_and_ended_notices_are_hidden(self):
        now = timezone.now()
        notice(title="off", is_active=False)
        notice(title="later", starts_at=now + timedelta(days=1))
        notice(title="over", ends_at=now - timedelta(minutes=1))
        self.assertEqual(list(Notice.objects.current()), [])

    def test_inside_its_dates(self):
        now = timezone.now()
        n = notice(starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=1))
        self.assertEqual(list(Notice.objects.current()), [n])

    def test_newest_first(self):
        old, new = notice(title="old"), notice(title="new")
        self.assertEqual(list(Notice.objects.current()), [new, old])


class NoticePopupTests(TestCase):
    def test_no_popup_without_notices(self):
        html = self.client.get("/").content.decode()
        self.assertNotIn("data-notice", html)
        self.assertNotIn("notice.js", html)

    def test_popup_lists_notices_with_markdown_in_every_design(self):
        notice(title="メンテナンスのお知らせ", body="**12月1日**に停止します。")
        for theme in ("classic", "twilight", "zine"):
            html = self.client.get(f"/?theme={theme}").content.decode()
            self.assertIn('class="quiz-dialog notice-dialog" data-notice', html, theme)
            self.assertIn("メンテナンスのお知らせ", html, theme)
            self.assertIn("<strong>12月1日</strong>", html, theme)
            self.assertIn("data-notice-open", html, theme)
            self.assertIn("posts/notice.js", html, theme)

    def test_key_changes_when_a_notice_is_edited(self):
        n = notice()
        Notice.objects.filter(pk=n.pk).update(updated_at=timezone.now() - timedelta(days=1))
        before = self._key()
        n.refresh_from_db()
        n.title = "変更"
        n.save()
        self.assertNotEqual(before, self._key())

    def test_body_is_sanitized(self):
        notice(body='<script>alert(1)</script> <a href="javascript:alert(1)">x</a>')
        html = self.client.get("/").content.decode()
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("javascript:alert", html)

    def test_shown_in_the_visitors_language(self):
        notice(title_ja="お知らせJA", title_ko="공지KO")
        self.assertIn("공지KO", self.client.get("/?lang=ko").content.decode())

    def _key(self):
        html = self.client.get("/").content.decode()
        return html.split('data-notice-key="', 1)[1].split('"', 1)[0]


class NoticePageTests(TestCase):
    def test_menu_links_to_the_page_only_while_there_are_notices(self):
        for theme in ("classic", "twilight", "zine"):
            self.assertNotIn('href="/notices/"', self.client.get(f"/?theme={theme}").content.decode(), theme)
        notice(title="キャンペーン")
        for theme in ("classic", "twilight", "zine"):
            self.assertIn('href="/notices/"', self.client.get(f"/?theme={theme}").content.decode(), theme)

    def test_page_shows_the_same_cards(self):
        notice(title="キャンペーン", style="campaign", body="1. 一\n2. 二")
        html = self.client.get("/notices/").content.decode()
        self.assertIn('<h1 class="article-title">お知らせ</h1>', html)
        self.assertIn('class="notice-item is-campaign"', html)
        self.assertRegex(html, r'href="/notices/" aria-current="page"')
        self.assertIn("data-notice-here", html)   # notice.js: no popup on this page

    def test_page_without_notices(self):
        r = self.client.get("/notices/?lang=zh-hant")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "目前沒有公告。")


class NoticeAdminTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))

    def test_add_page_has_markdown_editor_and_translate(self):
        html = self.client.get("/admin/posts/notice/add/").content.decode()
        self.assertIn('name="body_ja"', html)
        self.assertIn("md_editor.js", html)
        self.assertIn("Translate", html)

    def test_add_notice(self):
        r = self.client.post("/admin/posts/notice/add/", {
            "title_ja": "新しいお知らせ", "style": "normal", "body_ja": "本文", "is_active": "on", "_save": "Save"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Notice.objects.get().title_ja, "新しいお知らせ")

    def test_end_must_be_after_start(self):
        r = self.client.post("/admin/posts/notice/add/", {
            "title_ja": "x", "style": "normal", "is_active": "on",
            "starts_at_0": "2026-12-02", "starts_at_1": "10:00",
            "ends_at_0": "2026-12-01", "ends_at_1": "10:00", "_save": "Save"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Notice.objects.exists())

    def test_list_shows_whether_it_is_shown_now(self):
        notice(title="見える")
        self.assertContains(self.client.get("/admin/posts/notice/"), "Shown now")


class CampaignNoticeTests(TestCase):
    def test_campaign_card_with_steps_and_button(self):
        notice(title="クイズに答えて、プレゼントをゲット！", style="campaign",
               body="1. クイズに正解しよう！\n2. スクリーンショット！\n3. ストーリーズに投稿！",
               button_label="クイズに挑戦する", button_url="/p/quiz/")
        html = self.client.get("/").content.decode()
        self.assertIn('class="notice-item is-campaign"', html)
        self.assertIn("notice-gift", html)
        body = html.split('class="notice-body">', 1)[1].split("</div>", 1)[0]
        self.assertEqual(body.count("<li>"), 3)
        self.assertIn("<ol>", body)
        self.assertIn('href="/p/quiz/" data-notice-seen>', html)   # same site: same tab

    def test_external_button_opens_a_new_tab(self):
        notice(button_label="Instagram", button_url="https://www.instagram.com/")
        self.assertIn('target="_blank" rel="noopener"', self.client.get("/").content.decode())

    def test_normal_notice_has_no_banner(self):
        notice()
        self.assertNotIn("notice-gift", self.client.get("/").content.decode())


class NoticeButtonValidationTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))

    def post(self, **extra):
        return self.client.post("/admin/posts/notice/add/", {
            "title_ja": "x", "style": "campaign", "is_active": "on", "_save": "Save", **extra})

    def test_button_needs_text_and_link_together(self):
        self.assertEqual(self.post(button_url="/p/a/").status_code, 200)
        self.assertEqual(self.post(button_label_ja="押す").status_code, 200)
        self.assertFalse(Notice.objects.exists())

    def test_link_must_be_this_site_or_http(self):
        for bad in ("javascript:alert(1)", "//evil.example", "p/a/"):
            self.assertEqual(self.post(button_label_ja="押す", button_url=bad).status_code, 200, bad)
        self.assertFalse(Notice.objects.exists())
        self.assertEqual(self.post(button_label_ja="押す", button_url="/p/a/").status_code, 302)


@override_settings(GEMINI_API_KEY="test-key")
class NoticeTranslationTests(TestCase):
    def test_translate_fills_title_and_body(self):
        n = notice(title_ja="題", body_ja="本文")
        reply = {"ko": {"title": "제목", "body": "본문"},
                 "zh-hant": {"title": "標題", "body": "內文"}, "source_body": "本文"}
        with mock.patch("posts.translate.call_gemini", return_value=reply):
            translate_object(n, "ja")
        n.refresh_from_db()
        self.assertEqual((n.title_ko, n.body_zh_hant), ("제목", "內文"))
