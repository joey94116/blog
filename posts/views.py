from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils.http import content_disposition_header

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
    return render(request, "posts/home.html", {"audiences": audiences})


def about(request):
    return render(request, "posts/about.html")


def audience_list(request, slug):
    audience = get_object_or_404(Audience, slug=slug)
    posts = _published_for_listing().filter(audiences=audience)
    current = None
    category_slug = request.GET.get("category")
    if category_slug:
        current = get_object_or_404(Category, slug=category_slug)
        posts = posts.filter(category=current)
    return render(request, "posts/audience_list.html", {
        "audience": audience,
        "current_category": current,
        "page_obj": _paginate(request, posts),
        "page_query": urlencode({"category": current.slug}) + "&" if current else "",
    })


def _paginate(request, posts):
    return Paginator(posts, PAGE_SIZE).get_page(request.GET.get("page"))


def post_list(request):
    q = request.GET.get("q", "").strip()
    if q:
        # Search is flat across all categories.
        posts = Post.objects.published().filter(
            Q(title__icontains=q) | Q(summary__icontains=q) | Q(body__icontains=q))
        return render(request, "posts/post_list.html", {
            "page_obj": _paginate(request, posts.select_related("category").prefetch_related("audiences")),
            "q": q,
            "page_query": urlencode({"q": q}) + "&",
        })

    sections = []
    for category in Category.objects.all():
        posts = _published_for_listing().filter(category=category)
        count = posts.count()
        if count:
            sections.append({"category": category, "posts": list(posts[:SECTION_SIZE]), "count": count})
    return render(request, "posts/post_list.html", {"sections": sections})


def category_list(request, slug):
    category = get_object_or_404(Category, slug=slug)
    posts = _published_for_listing().filter(category=category)
    return render(request, "posts/post_list.html", {
        "page_obj": _paginate(request, posts),
        "current_category": category,
        "page_query": "",
    })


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
