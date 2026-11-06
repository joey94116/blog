from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils.http import content_disposition_header

from posts.models import Category, Post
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


def home(request):
    return render(request, "posts/home.html")


def _paginate(request, posts):
    return Paginator(posts, PAGE_SIZE).get_page(request.GET.get("page"))


def post_list(request):
    q = request.GET.get("q", "").strip()
    if q:
        # Search is flat across all categories.
        posts = Post.objects.published().filter(
            Q(title__icontains=q) | Q(summary__icontains=q) | Q(body__icontains=q))
        return render(request, "posts/post_list.html", {
            "page_obj": _paginate(request, posts.select_related("category")),
            "q": q,
            "page_query": urlencode({"q": q}) + "&",
        })

    sections = []
    for category in Category.objects.all():
        posts = Post.objects.published().filter(category=category).select_related("category")
        count = posts.count()
        if count:
            sections.append({"category": category, "posts": list(posts[:SECTION_SIZE]), "count": count})
    return render(request, "posts/post_list.html", {"sections": sections})


def category_list(request, slug):
    category = get_object_or_404(Category, slug=slug)
    posts = Post.objects.published().filter(category=category).select_related("category")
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
