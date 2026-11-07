from django.db import migrations, models

INITIAL = [
    ("self", "本人", "いま悩んでいるあなたへ。", 0),
    ("parents", "保護者", "子どもを支えるあなたへ。", 1),
    ("friends", "友だち・同級生", "そばにいるあなたへ。", 2),
    ("teachers", "先生", "教室から見守るあなたへ。", 3),
]


def create_audiences(apps, schema_editor):
    Audience = apps.get_model("posts", "Audience")
    Post = apps.get_model("posts", "Post")
    for slug, name, tagline, order in INITIAL:
        Audience.objects.get_or_create(slug=slug, defaults={"name": name, "tagline": tagline, "order": order})
    # Existing posts are written for the person themself.
    honnin = Audience.objects.get(slug="self")
    for post in Post.objects.all():
        post.audiences.add(honnin)


class Migration(migrations.Migration):
    dependencies = [("posts", "0002_category")]

    operations = [
        migrations.CreateModel(
            name="Audience",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=40, verbose_name="名前")),
                ("slug", models.SlugField(unique=True, verbose_name="スラッグ")),
                ("tagline", models.CharField(blank=True, max_length=80, verbose_name="ひとこと")),
                ("order", models.PositiveIntegerField(default=0, verbose_name="並び順")),
            ],
            options={"verbose_name": "対象", "verbose_name_plural": "対象", "ordering": ["order", "id"]},
        ),
        migrations.AddField(
            model_name="post",
            name="audiences",
            field=models.ManyToManyField(blank=True, help_text="この記事が向いている立場をすべて選んでください。",
                                         related_name="posts", to="posts.audience", verbose_name="対象"),
        ),
        migrations.RunPython(create_audiences, migrations.RunPython.noop),
    ]
