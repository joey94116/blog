from posts.models import Post


def make_post(**kw) -> Post:
    defaults = {"title": "t", "summary": "s", "body": "b"}
    defaults.update(kw)
    return Post.objects.create(**defaults)
