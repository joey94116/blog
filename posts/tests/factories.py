from posts.models import Audience, Category, Post


def make_category(slug="life", name=None, order=0) -> Category:
    names = {"study": "学業", "relationships": "人間関係", "life": "生活"}
    cat, _ = Category.objects.get_or_create(
        slug=slug, defaults={"name": name or names.get(slug, slug), "order": order})
    return cat


def audience(slug="self") -> Audience:
    # The four audiences are created by migration 0003.
    return Audience.objects.get(slug=slug)


def make_post(**kw) -> Post:
    defaults = {"title": "t", "summary": "s", "body": "b"}
    defaults.update(kw)
    if "category" not in defaults:
        defaults["category"] = make_category()
    return Post.objects.create(**defaults)
