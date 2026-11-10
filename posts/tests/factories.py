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
    # A plain title= etc. fills the active language's column; skip that default
    # when the test sets a specific language (title_zh_hant=...) itself.
    defaults = {f: v for f, v in {"title": "t", "summary": "s", "body": "b"}.items()
                if not any(k.startswith(f"{f}_") for k in kw)}
    defaults.update(kw)
    if "category" not in defaults:
        defaults["category"] = make_category()
    return Post.objects.create(**defaults)
