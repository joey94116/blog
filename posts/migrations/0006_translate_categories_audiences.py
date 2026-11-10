"""Korean / Traditional Chinese names for the built-in categories and
audiences. Only fills empty fields, so edits made in the admin are kept."""

from django.db import migrations

CATEGORIES = {
    "study": {"name": ("학업", "學業")},
    "relationships": {"name": ("인간관계", "人際關係")},
    "life": {"name": ("생활", "生活")},
}
AUDIENCES = {
    "self": {"name": ("당사자", "本人"), "tagline": ("지금 고민하고 있는 당신에게.", "給正在煩惱的你。")},
    "parents": {"name": ("보호자", "家長"), "tagline": ("아이를 돕는 당신에게.", "給支持孩子的你。")},
    "friends": {"name": ("친구・동급생", "朋友・同學"), "tagline": ("곁에 있는 당신에게.", "給陪在身邊的你。")},
    "teachers": {"name": ("선생님", "老師"), "tagline": ("교실에서 지켜보는 당신에게.", "給在教室守護的你。")},
}


def fill(apps, schema_editor):
    for model_name, table in (("Category", CATEGORIES), ("Audience", AUDIENCES)):
        Model = apps.get_model("posts", model_name)
        for obj in Model.objects.filter(slug__in=table):
            changed = []
            for field, (ko, zh) in table[obj.slug].items():
                for suffix, value in (("ko", ko), ("zh_hant", zh)):
                    name = f"{field}_{suffix}"
                    if not getattr(obj, name):
                        setattr(obj, name, value)
                        changed.append(name)
            if changed:
                obj.save(update_fields=changed)


class Migration(migrations.Migration):
    dependencies = [("posts", "0005_copy_japanese_content")]
    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
