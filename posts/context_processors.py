from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.translation import gettext as _

from posts.models import Category, Notice, Post

# Themes drawn with the magazine layout (they differ only in palette).
MAGAZINE_THEMES = ("magazine", "sunny", "twilight")
# Each theme's page frame and the card used in post lists.
LAYOUTS = {
    "classic": ("base.html", "posts/_card.html"),
    "zine": ("zine/base.html", "posts/zine/_card.html"),
    **{t: ("magazine/base.html", "posts/magazine/_card.html") for t in MAGAZINE_THEMES},
}


def site(request):
    theme = getattr(request, "site_theme", settings.SITE_THEME)
    magazine = theme in MAGAZINE_THEMES
    base_template, card_template = LAYOUTS.get(theme, LAYOUTS["classic"])
    return {
        "SITE_NAME": settings.SITE_NAME,
        "GROUP_NAME": settings.GROUP_NAME,
        "SITE_URL": settings.SITE_URL,
        "INSTAGRAM_URL": settings.INSTAGRAM_URL,
        "X_URL": settings.X_URL,
        "GITHUB_URL": settings.GITHUB_URL,
        "JS_I18N": js_strings(),
        "LANG_NEXT_URL": _without_lang_param(request),
        "SITE_THEME": theme,
        "BASE_TEMPLATE": base_template,
        "CARD_TEMPLATE": card_template,
        # Headline ticker at the top of the magazine design (lazy: queried only when drawn).
        "TICKER_POSTS": Post.objects.published().only("slug", "title", "title_ja", "title_ko", "title_zh_hant")[:8]
        if magazine else None,
        # The お知らせ popup (templates/_notice.html). Lazy: queried only when a page draws it.
        "NOTICES": Notice.objects.current(),
        "CATEGORIES": Category.objects.order_by("order", "id").annotate(published_count=Count(
            "posts",
            filter=Q(posts__status=Post.Status.PUBLISHED, posts__published_at__lte=timezone.now()),
        )),
    }


def js_strings() -> dict:
    """UI text used by theme.js / search.js / quiz.js, in the active language.
    %(name)s placeholders are filled in by window.siteT() in base.html."""
    return {
        "theme_to_light": _("昼間モードにする"),
        "theme_to_dark": _("夜間モードにする"),
        "search_empty_query": _("キーワードを入力してください。"),
        "search_no_hits": _("「%(q)s」に一致する記事はありません。"),
        "search_hits": _("「%(q)s」の検索結果：%(n)s件"),
        "search_load_failed": _("検索データを読み込めませんでした。"),
        "quiz_progress": _("第%(i)s問 / 全%(n)s問"),
        "quiz_wrong": _("不正解。もう一度選んでください。"),
        "quiz_correct": _("正解！"),
        "quiz_see_result": _("結果を見る"),
        "quiz_next": _("次の問題"),
        "quiz_seal": _("完了"),
        "quiz_score": _("%(n)s問中%(c)s問正解"),
        "quiz_retry": _("もう一度"),
        "quiz_pick": _("正しい選択肢を選びましょう！"),
        "quiz_order": _("正しい順番になるように、カードをタップしましょう！"),
        "quiz_order_wrong": _("順番がちがうところがあります。もう一度並べてみましょう。"),
        "quiz_order_answer": _("あなたの順番"),
        "quiz_order_cards": _("のこりのカード"),
        "quiz_order_back": _("%(text)s（タップでもどす）"),
        "quiz_scene": _("いちばん良い対応を選びましょう！"),
        "cover_missing": _("画像が必要です"),
    }


def _without_lang_param(request) -> str:
    """Where the language menu returns to: this page minus any ?lang=, which
    would otherwise override the language just chosen."""
    params = request.GET.copy()
    params.pop("lang", None)
    params.pop("theme", None)
    query = params.urlencode()
    return request.path + (f"?{query}" if query else "")
