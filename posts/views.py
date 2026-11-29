from django.core.paginator import EmptyPage, Paginator
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils.html import strip_tags
from django.utils.http import content_disposition_header

from posts.context_processors import MAGAZINE_THEMES
from posts.models import Audience, Category, Post
from posts.qr import qr_png, share_url
from posts.quiz import quiz_payload

PAGE_SIZE = 10
SECTION_SIZE = 3  # posts per category on the ブログ overview


def _get_visible_post(request, slug: str) -> Post:
    qs = Post.objects.all() if request.user.is_staff else Post.objects.published()
    try:
        return qs.get(slug=slug)
    except Post.DoesNotExist:
        raise Http404


def _published_for_listing():
    return Post.objects.published().select_related("category").prefetch_related("audiences")


# Illustrations for the home entry tiles (posts/static/posts/img/).
AUDIENCE_IMAGES = {
    "self": "struggle-sample.png",
    "parents": "parent-sample.png",
    "friends": "student-sample.png",
    "teachers": "teacher-sample.png",
}


def home(request):
    audiences = list(Audience.objects.order_by("order", "id").annotate(published_count=Count(
        "posts", filter=Q(posts__in=Post.objects.published().values("pk")))))
    for a in audiences:
        a.image = AUDIENCE_IMAGES.get(a.slug)
    theme = getattr(request, "site_theme", None)
    if theme == "zine":
        return render(request, "posts/zine/home.html", {
            "audiences": audiences,
            "latest_posts": list(_published_for_listing()[:5]),
        })
    if theme in MAGAZINE_THEMES:
        return render(request, "posts/magazine/home.html", {
            "audiences": audiences,
            "latest_posts": list(_published_for_listing()[:9]),
        })
    return render(request, "posts/home.html", {"audiences": audiences})


def about(request):
    return render(request, "posts/about.html")


def support(request):
    return render(request, "posts/support.html")


def notices(request):
    """The お知らせ page: the same notices as the popup (NOTICES, from the context processor)."""
    return render(request, "posts/notices.html")


def _page(posts, page: int):
    """Path-based pagination (/page/N/) so every page is a static file.
    An empty first page is allowed; any other out-of-range page is a 404."""
    try:
        return Paginator(posts, PAGE_SIZE).page(page)
    except EmptyPage:
        raise Http404


def _listing(request, template, posts, base_url, page, **extra):
    if page == 1 and request.resolver_match.kwargs.get("page") == 1:
        raise Http404  # /page/1/ duplicates the bare URL
    page_obj = _page(posts, page)
    return render(request, template, {"page_obj": page_obj, "pager_base": base_url, **extra})


def post_list(request):
    sections = []
    for category in Category.objects.all():
        posts = _published_for_listing().filter(category=category)
        count = posts.count()
        if count:
            sections.append({"category": category, "posts": list(posts[:SECTION_SIZE]), "count": count})
    return render(request, "posts/post_list.html", {"sections": sections})


def category_list(request, slug, page=1):
    category = get_object_or_404(Category, slug=slug)
    posts = _published_for_listing().filter(category=category)
    return _listing(request, "posts/post_list.html", posts, category.get_absolute_url(), page,
                    current_category=category)


def audience_list(request, slug, category_slug=None, page=1):
    audience = get_object_or_404(Audience, slug=slug)
    posts = _published_for_listing().filter(audiences=audience)
    current = None
    base_url = audience.get_absolute_url()
    if category_slug:
        current = get_object_or_404(Category, slug=category_slug)
        posts = posts.filter(category=current)
        base_url = f"{base_url}c/{current.slug}/"
    return _listing(request, "posts/audience_list.html", posts, base_url, page,
                    audience=audience, current_category=current)


def search(request):
    return render(request, "posts/search.html")


def search_index(request):
    """Every published post as JSON; /search/ filters it in the browser."""
    entries = []
    for post in _published_for_listing():
        entries.append({
            "url": post.get_absolute_url(),
            "title": post.title,
            "summary": post.summary,
            "text": strip_tags(post.body_html),
            "category": post.category.name,
            "audiences": [a.name for a in post.audiences.all()],
            "date": post.published_at.strftime("%Y.%m.%d"),
            "cover": post.cover.url if post.cover else "",
        })
    return JsonResponse(entries, safe=False, json_dumps_params={"ensure_ascii": False})


def post_detail(request, slug):
    post = _get_visible_post(request, slug)
    return render(request, "posts/post_detail.html", {
        "post": post,
        "share_url": share_url(post),
        "quiz": quiz_payload(post),
        "is_preview": not Post.objects.published().filter(pk=post.pk).exists(),
    })


def post_qr(request, slug):
    post = _get_visible_post(request, slug)
    response = HttpResponse(qr_png(share_url(post)), content_type="image/png")
    if "download" in request.GET:
        response["Content-Disposition"] = content_disposition_header(True, f"{post.slug}-qr.png")
    return response
