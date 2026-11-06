from django.core.paginator import Paginator
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils.http import content_disposition_header

from posts.models import Post
from posts.qr import qr_png, share_url
from posts.quiz import quiz_payload

PAGE_SIZE = 10


def _get_visible_post(request, slug: str) -> Post:
    qs = Post.objects.all() if request.user.is_staff else Post.objects.published()
    try:
        return qs.get(slug=slug)
    except Post.DoesNotExist:
        raise Http404


def home(request):
    return render(request, "posts/home.html")


def post_list(request):
    page_obj = Paginator(Post.objects.published(), PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "posts/post_list.html", {"page_obj": page_obj})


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
