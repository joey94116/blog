from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone

from posts.models import Category, Post


def site(request):
    return {
        "SITE_NAME": settings.SITE_NAME,
        "GROUP_NAME": settings.GROUP_NAME,
        "SITE_URL": settings.SITE_URL,
        "INSTAGRAM_URL": settings.INSTAGRAM_URL,
        "X_URL": settings.X_URL,
        "CATEGORIES": Category.objects.order_by("order", "id").annotate(published_count=Count(
            "posts",
            filter=Q(posts__status=Post.Status.PUBLISHED, posts__published_at__lte=timezone.now()),
        )),
    }
