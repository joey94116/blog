import json

from django.conf import settings
from django.test import TestCase

from posts.models import Choice, Question
from posts.tests.factories import audience, make_post


def as_lang(client, code):
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = code


class LanguageSelectionTests(TestCase):
    def test_default_is_japanese(self):
        html = self.client.get("/").content.decode()
        self.assertIn('<html lang="ja">', html)
        self.assertIn(">ホーム</a>", html)

    def test_browser_language_is_ignored(self):
        html = self.client.get("/", HTTP_ACCEPT_LANGUAGE="zh-TW,ko;q=0.8").content.decode()
        self.assertIn('<html lang="ja">', html)

    def test_cookie_switches_ui_text(self):
        for code, home, blog in (("ko", "홈", "블로그"), ("zh-hant", "首頁", "部落格")):
            as_lang(self.client, code)
            html = self.client.get("/").content.decode()
            self.assertIn(f'<html lang="{code}">', html)
            self.assertIn(f">{home}</a>", html)
            self.assertIn(f">{blog}</a>", html)

    def test_unknown_cookie_falls_back_to_japanese(self):
        as_lang(self.client, "fr")
        self.assertIn('<html lang="ja">', self.client.get("/").content.decode())

    def test_menu_posts_to_set_language_and_marks_current(self):
        as_lang(self.client, "ko")
        html = self.client.get("/about/").content.decode()
        self.assertIn('action="/i18n/setlang/"', html)
        self.assertIn('<input type="hidden" name="next" value="/about/">', html)
        self.assertRegex(html, r'value="ko"[^>]*aria-pressed="true"')
        self.assertRegex(html, r'value="ja"[^>]*aria-pressed="false"')

    def test_set_language_sets_cookie_and_returns(self):
        r = self.client.post("/i18n/setlang/", {"language": "zh-hant", "next": "/about/"})
        self.assertRedirects(r, "/about/", fetch_redirect_response=False)
        self.assertEqual(r.cookies[settings.LANGUAGE_COOKIE_NAME].value, "zh-hant")
        self.assertIn("什麼是邊緣智能？", self.client.get("/about/").content.decode())

    def test_korean_page_loads_korean_font(self):
        as_lang(self.client, "ko")
        self.assertIn("family=Noto+Sans+KR", self.client.get("/").content.decode())

    def test_js_strings_follow_language(self):
        as_lang(self.client, "zh-hant")
        html = self.client.get("/").content.decode()
        start = html.index('id="js-i18n"')
        data = json.loads(html[html.index(">", start) + 1:html.index("</script>", start)])
        self.assertEqual(data["quiz_next"], "下一題")


class ContentTranslationTests(TestCase):
    def test_built_in_categories_and_audiences_are_translated(self):
        make_post(slug="p", status="published")  # category "life"
        as_lang(self.client, "ko")
        html = self.client.get("/").content.decode()
        self.assertIn("생활", html)
        self.assertIn(audience("parents").name_ko, html)

    def test_post_shows_translation_when_written(self):
        make_post(slug="p", status="published", title_ja="和題", title_ko="한국어 제목")
        as_lang(self.client, "ko")
        self.assertContains(self.client.get("/p/p/"), "한국어 제목")

    def test_post_falls_back_to_japanese_when_empty(self):
        make_post(slug="p", status="published", title_ja="和題")
        as_lang(self.client, "zh-hant")
        self.assertContains(self.client.get("/p/p/"), "和題")

    def test_quiz_uses_translated_text(self):
        post = make_post(slug="p", status="published")
        q = Question.objects.create(post=post, text_ja="問い", text_ko="질문")
        Choice.objects.create(question=q, text_ja="はい", text_ko="네", is_correct=True)
        Choice.objects.create(question=q, text_ja="いいえ", is_correct=False)
        as_lang(self.client, "ko")
        html = self.client.get("/p/p/").content.decode()
        start = html.index('id="quiz-data"')
        quiz = json.loads(html[html.index(">", start) + 1:html.index("</script>", start)])
        self.assertEqual(quiz[0]["text"], "질문")
        self.assertEqual([c["text"] for c in quiz[0]["choices"]], ["네", "いいえ"])  # untranslated falls back
