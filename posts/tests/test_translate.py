import io
import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase, TransactionTestCase, override_settings

from posts.models import Choice, Post, Question
from posts.tests.factories import make_category, make_post
from posts.translate import TranslationError, build_payload, call_gemini, translate_object


def make_quiz(post):
    q = Question.objects.create(post=post, text_zh_hant="問題", explanation_zh_hant="說明")
    yes = Choice.objects.create(question=q, text_zh_hant="是", is_correct=True)
    no = Choice.objects.create(question=q, text_zh_hant="否", is_correct=False)
    return q, yes, no


def fake_reply(post, q, yes, no):
    def one(prefix):
        return {"title": f"{prefix}題", "summary": f"{prefix}概", "body": f"# {prefix}",
                "questions": [{"id": q.pk, "text": f"{prefix}Q", "explanation": f"{prefix}E",
                               "choices": [{"id": yes.pk, "text": f"{prefix}Y"},
                                           {"id": no.pk, "text": f"{prefix}N"}]}]}
    return {"ja": one("ja"), "ko": one("ko")}


@override_settings(GEMINI_API_KEY="test-key")
class TranslatePostTests(TestCase):
    def setUp(self):
        # These tests must never reach the real API.
        blocker = mock.patch("urllib.request.urlopen", side_effect=AssertionError("network call"))
        blocker.start()
        self.addCleanup(blocker.stop)
        self.post = make_post(slug="zh", title_zh_hant="中文標題", summary_zh_hant="摘要", body_zh_hant="內文")
        self.q, self.yes, self.no = make_quiz(self.post)

    def test_payload_uses_source_language(self):
        payload = build_payload(self.post, "zh-hant")
        self.assertEqual(payload["title"], "中文標題")
        self.assertEqual(payload["questions"][0]["choices"][0]["text"], "是")

    def test_fills_other_languages_including_quiz(self):
        reply = fake_reply(self.post, self.q, self.yes, self.no)
        with mock.patch("posts.translate.call_gemini", return_value=reply) as call:
            filled, targets = translate_object(self.post, "zh-hant")
        self.assertEqual(targets, ["ja", "ko"])
        self.assertEqual(call.call_args.args[1:3], ("zh-hant", ["ja", "ko"]))
        self.assertIn("blog post", call.call_args.args[3])
        self.assertEqual(filled, 2 * (3 + 2 + 2))
        post = Post.objects.get(pk=self.post.pk)
        self.assertEqual((post.title_ja, post.title_ko, post.body_ko), ("ja題", "ko題", "# ko"))
        self.assertEqual(Question.objects.get(pk=self.q.pk).explanation_ko, "koE")
        self.assertEqual(Choice.objects.get(pk=self.no.pk).text_ja, "jaN")
        self.assertEqual(Post.objects.get(pk=self.post.pk).title_zh_hant, "中文標題")

    def test_replaces_existing_translations(self):
        Post.objects.filter(pk=self.post.pk).update(title_ko="옛 제목", body_ko="옛 본문")
        self.post.refresh_from_db()
        reply = fake_reply(self.post, self.q, self.yes, self.no)
        with mock.patch("posts.translate.call_gemini", return_value=reply):
            translate_object(self.post, "zh-hant")
        post = Post.objects.get(pk=self.post.pk)
        self.assertEqual((post.title_ko, post.body_ko), ("ko題", "# ko"))
        self.assertEqual(post.title_zh_hant, "中文標題")   # the source is untouched

    def test_empty_reply_does_not_wipe_a_field(self):
        Post.objects.filter(pk=self.post.pk).update(title_ko="옛 제목")
        self.post.refresh_from_db()
        reply = fake_reply(self.post, self.q, self.yes, self.no)
        reply["ko"]["title"] = ""
        with mock.patch("posts.translate.call_gemini", return_value=reply):
            translate_object(self.post, "zh-hant")
        self.assertEqual(Post.objects.get(pk=self.post.pk).title_ko, "옛 제목")

    def test_empty_source_is_an_error(self):
        with self.assertRaisesMessage(TranslationError, "no Korean text"):
            translate_object(self.post, "ko")

    def test_detects_the_written_language(self):
        from posts.translate import detect_source
        self.assertEqual(detect_source(self.post), "zh-hant")
        empty = make_post(slug="empty", title_ko="", summary_ko="", body_ko="")
        with self.assertRaises(TranslationError):
            detect_source(empty)

    @override_settings(GEMINI_API_KEY="")
    def test_missing_key_is_an_error(self):
        with self.assertRaisesMessage(TranslationError, "GEMINI_API_KEY"):
            translate_object(self.post, "zh-hant")


@override_settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-test")
class CallGeminiTests(TestCase):
    def reply(self, parts):
        body = json.dumps({"candidates": [{"content": {"parts": parts}}]}).encode()
        return mock.MagicMock(__enter__=lambda s: io.BytesIO(body), __exit__=lambda *a: False)

    def test_request_shape_and_reply_parsing(self):
        parts = [{"text": "thinking...", "thought": True}, {"text": '{"ko": {"title": "제목"}}'}]
        with mock.patch("urllib.request.urlopen", return_value=self.reply(parts)) as urlopen:
            result = call_gemini({"title": "題"}, "ja", ["ko"])
        self.assertEqual(result, {"ko": {"title": "제목"}})
        req = urlopen.call_args.args[0]
        self.assertTrue(req.full_url.endswith("/models/gemini-test:generateContent"))
        self.assertEqual(req.get_header("X-goog-api-key"), "test-key")
        sent = json.loads(req.data)
        self.assertEqual(sent["generationConfig"]["responseMimeType"], "application/json")
        self.assertIn('"題"', sent["contents"][0]["parts"][0]["text"])

    def busy(self, code=503):
        import urllib.error
        return urllib.error.HTTPError("u", code, "busy", {}, io.BytesIO(b"{}"))

    @override_settings(GEMINI_FALLBACK_MODEL="gemini-lite")
    def test_busy_main_model_goes_straight_to_the_fallback(self):
        ok = self.reply([{"text": '{"ko": {}}'}])
        # main model: one 503 only; fallback: 429, then success
        effects = [self.busy(), self.busy(429), ok]
        with mock.patch("urllib.request.urlopen", side_effect=effects) as urlopen, \
                mock.patch("posts.translate.time.sleep") as sleep:
            self.assertEqual(call_gemini({}, "ja", ["ko"]), {"ko": {}})
        urls = [c.args[0].full_url for c in urlopen.call_args_list]
        self.assertEqual([u.split("/models/")[1].split(":")[0] for u in urls],
                         ["gemini-test", "gemini-lite", "gemini-lite"])
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [0, 0, 2])
        self.assertEqual(urlopen.call_args_list[0].kwargs["timeout"], 20)   # short leash on the main model

    @override_settings(GEMINI_FALLBACK_MODEL="gemini-lite")
    def test_a_hanging_main_model_counts_as_busy(self):
        ok = self.reply([{"text": '{"ko": {}}'}])
        with mock.patch("urllib.request.urlopen", side_effect=[TimeoutError("timed out"), ok]) as urlopen, \
                mock.patch("posts.translate.time.sleep"):
            self.assertEqual(call_gemini({}, "ja", ["ko"]), {"ko": {}})
        self.assertEqual(urlopen.call_count, 2)

    @override_settings(GEMINI_FALLBACK_MODEL="gemini-lite")
    def test_stops_at_the_deadline(self):
        import itertools
        clock = itertools.count(0, 40)   # each attempt "takes" 40 s
        with mock.patch("urllib.request.urlopen", side_effect=lambda *a, **k: (_ for _ in ()).throw(self.busy())) as urlopen, \
                mock.patch("posts.translate.time.sleep"), \
                mock.patch("posts.translate.time.monotonic", side_effect=lambda: next(clock)):
            with self.assertRaisesMessage(TranslationError, "Your changes are saved"):
                call_gemini({}, "ja", ["ko"])
        self.assertLess(urlopen.call_count, 3)

    @override_settings(GEMINI_FALLBACK_MODEL="gemini-lite")
    def test_gives_a_friendly_error_when_still_busy(self):
        with mock.patch("urllib.request.urlopen", side_effect=lambda *a, **k: (_ for _ in ()).throw(self.busy())), \
                mock.patch("posts.translate.time.sleep"):
            with self.assertRaisesMessage(TranslationError, "Your changes are saved"):
                call_gemini({}, "ja", ["ko"])

    def test_other_http_errors_are_not_retried(self):
        with mock.patch("urllib.request.urlopen", side_effect=[self.busy(400)]) as urlopen, \
                mock.patch("posts.translate.time.sleep"):
            with self.assertRaisesMessage(TranslationError, "HTTP 400"):
                call_gemini({}, "ja", ["ko"])
        self.assertEqual(urlopen.call_count, 1)

    def test_non_json_reply_is_an_error(self):
        with mock.patch("urllib.request.urlopen", return_value=self.reply([{"text": "sorry"}])):
            with self.assertRaises(TranslationError):
                call_gemini({}, "ja", ["ko"])


class AnyLanguagePostTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))
        self.category = make_category()

    def form_data(self, **fields):
        data = {
            "slug": "new", "category": self.category.pk, "status": "draft",
            "questions-TOTAL_FORMS": "0", "questions-INITIAL_FORMS": "0",
            "questions-MIN_NUM_FORMS": "0", "questions-MAX_NUM_FORMS": "1000",
        }
        data.update(fields)
        return data

    def test_post_written_only_in_chinese_saves(self):
        r = self.client.post("/admin/posts/post/add/", self.form_data(
            title_zh_hant="標題", summary_zh_hant="摘要", body_zh_hant="內文"))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Post.objects.get(slug="new").title_zh_hant, "標題")

    def test_post_with_no_language_is_rejected(self):
        r = self.client.post("/admin/posts/post/add/", self.form_data())
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Fill this in for at least one language.")
        self.assertFalse(Post.objects.filter(slug="new").exists())

    @override_settings(GEMINI_API_KEY="test-key")
    def test_save_and_translate_button(self):
        with mock.patch("posts.admin.translate_object", return_value=(6, ["ja", "ko"])) as tr:
            r = self.client.post("/admin/posts/post/add/", self.form_data(
                title_zh_hant="標題", summary_zh_hant="摘要", body_zh_hant="內文", _translate="1"))
        post = Post.objects.get(slug="new")
        self.assertRedirects(r, f"/admin/posts/post/{post.pk}/change/", fetch_redirect_response=False)
        self.assertEqual(tr.call_args.args, (post, "zh-hant"))
        self.assertIn("Saved and translated from 中文", [str(m) for m in get_messages(r.wsgi_request)][0])

    @override_settings(GEMINI_API_KEY="test-key")
    def test_source_is_the_language_being_edited(self):
        # Every language has text; the one selected in the language bar wins.
        with mock.patch("posts.admin.translate_object", return_value=(6, ["ja", "zh-hant"])) as tr:
            self.client.post("/admin/posts/post/add/", self.form_data(
                title_ja="和題", body_ja="長い日本語の本文です" * 5, summary_ja="概",
                title_ko="제목", body_ko="짧음", summary_ko="요약",
                _translate="1", _translate_source="ko"))
        self.assertEqual(tr.call_args.args[1], "ko")

    @override_settings(GEMINI_API_KEY="test-key")
    def test_empty_selected_language_falls_back_to_the_written_one(self):
        with mock.patch("posts.admin.translate_object", return_value=(6, ["ja", "ko"])) as tr:
            self.client.post("/admin/posts/post/add/", self.form_data(
                title_zh_hant="標題", summary_zh_hant="摘要", body_zh_hant="內文",
                _translate="1", _translate_source="ja"))
        self.assertEqual(tr.call_args.args[1], "zh-hant")

    @override_settings(GEMINI_API_KEY="test-key")
    def test_translation_failure_still_saves(self):
        with mock.patch("posts.admin.translate_object", side_effect=TranslationError("boom")):
            r = self.client.post("/admin/posts/post/add/", self.form_data(
                title_zh_hant="標題", summary_zh_hant="摘要", body_zh_hant="內文", _translate="1"))
        self.assertTrue(Post.objects.filter(slug="new").exists())
        self.assertIn("translation failed: boom", [str(m) for m in get_messages(r.wsgi_request)][0])

    @override_settings(GEMINI_API_KEY="")
    def test_buttons_hidden_without_key(self):
        r = self.client.get("/admin/posts/post/add/")
        self.assertContains(r, "Translation is off")
        self.assertNotContains(r, 'name="_translate"')

    @override_settings(GEMINI_API_KEY="test-key")
    def test_change_page_has_buttons_and_preview_links(self):
        post = make_post(slug="p")
        r = self.client.get(f"/admin/posts/post/{post.pk}/change/")
        self.assertContains(r, 'name="_translate" value="1"')
        self.assertContains(r, 'href="/p/p/?lang=ko"')


class FallbackAndPreviewTests(TestCase):
    def test_chinese_only_post_shows_chinese_to_japanese_readers(self):
        make_post(slug="zh", status="published", title_zh_hant="只有中文")
        self.assertContains(self.client.get("/p/zh/"), "只有中文")

    def test_lang_param_previews_without_changing_cookie(self):
        make_post(slug="p", status="published", title_ja="和題", title_ko="한국어")
        r = self.client.get("/p/p/?lang=ko")
        self.assertContains(r, '<html lang="ko">')
        self.assertContains(r, "한국어")
        self.assertNotIn("django_language", r.cookies)
        # Picking a language from the menu must not land back on ?lang=ko.
        self.assertContains(r, '<input type="hidden" name="next" value="/p/p/">', html=True)


@override_settings(GEMINI_API_KEY="test-key")
class TranslateOutsideTransactionTests(TransactionTestCase):
    """Gemini is slow; calling it inside the admin's save transaction kept
    SQLite write-locked and made other saves fail with 'database is locked'."""

    def test_translation_runs_after_the_save_commits(self):
        from django.db import connection
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))
        seen = {}

        def fake_translate(post, source):
            seen["in_transaction"] = connection.in_atomic_block
            seen["committed"] = Post.objects.filter(pk=post.pk).exists()
            return 3, ["ja", "ko"]

        with mock.patch("posts.admin.translate_object", side_effect=fake_translate):
            self.client.post("/admin/posts/post/add/", {
                "slug": "new", "category": make_category().pk, "status": "draft",
                "title_zh_hant": "標題", "summary_zh_hant": "摘要", "body_zh_hant": "內文",
                "questions-TOTAL_FORMS": "0", "questions-INITIAL_FORMS": "0",
                "questions-MIN_NUM_FORMS": "0", "questions-MAX_NUM_FORMS": "1000",
                "_translate": "1"})
        self.assertEqual(seen, {"in_transaction": False, "committed": True})


@override_settings(GEMINI_API_KEY="test-key")
class OtherModelTranslationTests(TestCase):
    def setUp(self):
        blocker = mock.patch("urllib.request.urlopen", side_effect=AssertionError("network call"))
        blocker.start()
        self.addCleanup(blocker.stop)

    def test_category_name(self):
        from posts.models import Category
        cat = Category.objects.create(slug="money", name_zh_hant="金錢")
        reply = {"ja": {"name": "お金"}, "ko": {"name": "돈"}}
        with mock.patch("posts.translate.call_gemini", return_value=reply) as call:
            filled, _ = translate_object(cat, "zh-hant")
        self.assertEqual(call.call_args.args[0], {"name": "金錢"})
        self.assertIn("category label", call.call_args.args[3])
        cat.refresh_from_db()
        self.assertEqual((filled, cat.name_ja, cat.name_ko), (2, "お金", "돈"))

    def test_audience_name_and_tagline(self):
        from posts.models import Audience
        a = Audience.objects.create(slug="sib", name_ja="きょうだい", tagline_ja="そばで見ているあなたへ。")
        reply = {"ko": {"name": "형제자매", "tagline": "곁에서 지켜보는 당신에게."},
                 "zh-hant": {"name": "兄弟姊妹", "tagline": "給在身邊看著的你。"}}
        with mock.patch("posts.translate.call_gemini", return_value=reply):
            translate_object(a, "ja")
        a.refresh_from_db()
        self.assertEqual((a.name_ko, a.tagline_zh_hant), ("형제자매", "給在身邊看著的你。"))

    def test_question_with_its_choices(self):
        post = make_post(slug="p")
        q, yes, no = make_quiz(post)
        reply = {"ja": {"text": "問い", "explanation": "解説",
                        "choices": [{"id": yes.pk, "text": "はい"}, {"id": no.pk, "text": "いいえ"}]}}
        with mock.patch("posts.translate.call_gemini", return_value=reply) as call:
            translate_object(q, "zh-hant")
        self.assertEqual([c["text"] for c in call.call_args.args[0]["choices"]], ["是", "否"])
        self.assertEqual(Question.objects.get(pk=q.pk).text_ja, "問い")
        self.assertEqual(Choice.objects.get(pk=no.pk).text_ja, "いいえ")

    def test_admin_pages_have_the_button(self):
        from posts.models import Category
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))
        cat = Category.objects.create(slug="money", name_zh_hant="金錢")
        q, _, _ = make_quiz(make_post(slug="p"))
        for url in ("/admin/posts/category/add/", f"/admin/posts/category/{cat.pk}/change/",
                    "/admin/posts/audience/add/", f"/admin/posts/question/{q.pk}/change/"):
            self.assertContains(self.client.get(url), 'name="_translate"', msg_prefix=url)

    def test_category_save_and_translate_from_admin(self):
        from posts.models import Category
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))
        with mock.patch("posts.admin.translate_object", return_value=(2, ["ja", "ko"])) as tr:
            r = self.client.post("/admin/posts/category/add/", {
                "name_zh_hant": "金錢", "slug": "money", "order": "0", "_translate": "1"})
        cat = Category.objects.get(slug="money")
        self.assertRedirects(r, f"/admin/posts/category/{cat.pk}/change/", fetch_redirect_response=False)
        self.assertEqual(tr.call_args.args, (cat, "zh-hant"))



@override_settings(GEMINI_API_KEY="test-key")
class MarkdownRepairTests(TestCase):
    """For posts, Gemini repairs the source body's Markdown before translating;
    the repair is saved only if the wording is unchanged."""

    SOURCE = "### \n**대화의 속도\n\n마치며\n* 하나\n* 둘"
    FIXED = "**대화의 속도**\n\n## 마치며\n\n- 하나\n- 둘"

    def setUp(self):
        blocker = mock.patch("urllib.request.urlopen", side_effect=AssertionError("network call"))
        blocker.start()
        self.addCleanup(blocker.stop)
        self.post = make_post(slug="ko", title_ko="제목", summary_ko="요약", body_ko=self.SOURCE)

    def reply(self, source_body):
        one = lambda p: {"title": f"{p}題", "summary": f"{p}概", "body": f"## {p}", "questions": []}
        return {"source_body": source_body, "ja": one("ja"), "zh-hant": one("zh")}

    def test_repair_is_requested_and_saved(self):
        with mock.patch("posts.translate.call_gemini", return_value=self.reply(self.FIXED)) as call:
            translate_object(self.post, "ko")
        self.assertTrue(call.call_args.kwargs["fix_markdown"])
        self.assertEqual(self.post.markdown_fix, "fixed")
        self.assertEqual(Post.objects.get(pk=self.post.pk).body_ko, self.FIXED)

    def test_repair_that_changes_wording_is_retried_alone(self):
        changed = self.FIXED.replace("하나", "셋")
        with mock.patch("posts.translate.call_gemini", return_value=self.reply(changed)), \
             mock.patch("posts.translate.repair_markdown", return_value=self.FIXED) as retry:
            translate_object(self.post, "ko")
        retry.assert_called_once_with(self.SOURCE, "ko")
        self.assertEqual(self.post.markdown_fix, "fixed")
        self.assertEqual(Post.objects.get(pk=self.post.pk).body_ko, self.FIXED)

    def test_repair_that_changes_wording_twice_is_rejected(self):
        changed = self.FIXED.replace("하나", "셋")
        with mock.patch("posts.translate.call_gemini", return_value=self.reply(changed)), \
             mock.patch("posts.translate.repair_markdown", return_value=changed):
            translate_object(self.post, "ko")
        self.assertEqual(self.post.markdown_fix, "rejected")
        self.assertIn("하나", self.post.markdown_fix_diff)
        self.assertIn("셋", self.post.markdown_fix_diff)
        self.assertEqual(Post.objects.get(pk=self.post.pk).body_ko, self.SOURCE)
        self.assertEqual(Post.objects.get(pk=self.post.pk).body_ja, "## ja")   # still translated

    def test_unchanged_body_is_not_rewritten(self):
        with mock.patch("posts.translate.call_gemini", return_value=self.reply(self.SOURCE)):
            translate_object(self.post, "ko")
        self.assertIsNone(self.post.markdown_fix)

    def test_other_models_are_not_repaired(self):
        cat = make_category(slug="c2", name="생활")
        cat.name_ko = "생활"
        cat.save()
        with mock.patch("posts.translate.call_gemini", return_value={"ja": {"name": "生活"}, "zh-hant": {"name": "生活"}}) as call:
            translate_object(cat, "ko")
        self.assertFalse(call.call_args.kwargs["fix_markdown"])

    def test_quote_style_and_escapes_are_not_wording(self):
        from posts.translate import _words_only
        self.assertEqual(_words_only("'왜?' \"네\""), _words_only("‘왜?’ “네”"))
        self.assertEqual(_words_only("a*b"), _words_only("a\\*b"))

    def test_rejected_repair_message_quotes_the_change(self):
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "x"))

        def fake(post, source):
            post.markdown_fix, post.markdown_fix_diff = "rejected", "“…하나…” → “…셋…”"
            return 3, ["ja", "zh-hant"]
        with mock.patch("posts.admin.translate_object", side_effect=fake):
            r = self.client.post(f"/admin/posts/post/{self.post.pk}/change/", {
                "slug": "ko", "category": self.post.category_id, "status": "draft",
                "title_ko": "제목", "summary_ko": "요약", "body_ko": self.SOURCE,
                "questions-TOTAL_FORMS": "0", "questions-INITIAL_FORMS": "0",
                "questions-MIN_NUM_FORMS": "0", "questions-MAX_NUM_FORMS": "1000",
                "_translate": "1", "_translate_source": "ko"})
        text = " ".join(str(m) for m in get_messages(r.wsgi_request))
        self.assertIn("It changed: “…하나…” → “…셋…”", text)

    def test_words_only_ignores_markdown(self):
        from posts.translate import _words_only
        self.assertEqual(_words_only(self.SOURCE), _words_only(self.FIXED))
        self.assertEqual(_words_only("1. a\n2) b\n> c\n---\n{: .large }"), "abc")
        self.assertNotEqual(_words_only("**a**"), _words_only("**b**"))
