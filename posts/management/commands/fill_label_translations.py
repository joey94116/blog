"""Fill the Korean / Traditional Chinese names of the built-in categories and
audiences (and the audience taglines).

Migration 0006 does this too, but only for rows that already existed with the
expected slugs when it ran. This command can be run any time: it matches a
row by slug *or* by its Japanese name, and only fills empty fields, so text
edited in the admin is kept.

    python manage.py fill_label_translations
"""

from django.core.management.base import BaseCommand

from posts.models import Audience, Category

# slug: (Japanese name, {field: (Korean, Traditional Chinese)})
CATEGORIES = {
    "study": ("学業", {"name": ("학업", "學業")}),
    "relationships": ("人間関係", {"name": ("인간관계", "人際關係")}),
    "life": ("生活", {"name": ("생활", "生活")}),
    "economy": ("経済", {"name": ("경제", "經濟")}),   # added in the admin later; matched by name
}
AUDIENCES = {
    "self": ("本人", {"name": ("당사자", "本人"),
                      "tagline": ("지금 고민하고 있는 당신에게.", "給正在煩惱的你。")}),
    "parents": ("保護者", {"name": ("보호자", "家長"),
                           "tagline": ("아이를 돕는 당신에게.", "給支持孩子的你。")}),
    "friends": ("友だち・同級生", {"name": ("친구・동급생", "朋友・同學"),
                                  "tagline": ("곁에 있는 당신에게.", "給陪在身邊的你。")}),
    "teachers": ("先生", {"name": ("선생님", "老師"),
                          "tagline": ("교실에서 지켜보는 당신에게.", "給在教室守護的你。")}),
}


class Command(BaseCommand):
    help = "Fill empty Korean/Chinese names of the built-in categories and audiences."

    def handle(self, *args, **options):
        total = 0
        for model, table in ((Category, CATEGORIES), (Audience, AUDIENCES)):
            by_ja = {ja: values for ja, values in table.values()}
            for obj in model.objects.all():
                values = table[obj.slug][1] if obj.slug in table else by_ja.get(obj.name_ja)
                if values is None:
                    self.stdout.write(f"  skipped {model.__name__} '{obj.slug}' ({obj.name_ja}): not a built-in one")
                    continue
                changed = []
                for field, (ko, zh) in values.items():
                    for suffix, value in (("ko", ko), ("zh_hant", zh)):
                        name = f"{field}_{suffix}"
                        if not getattr(obj, name):
                            setattr(obj, name, value)
                            changed.append(name)
                if changed:
                    obj.save(update_fields=changed)
                    total += len(changed)
                    self.stdout.write(f"  {model.__name__} '{obj.slug}': filled {', '.join(changed)}")
        self.stdout.write(self.style.SUCCESS(f"Done: {total} fields filled."))
