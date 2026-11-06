import django.db.models.deletion
from django.db import migrations, models

INITIAL = [("study", "学業", 0), ("relationships", "人間関係", 1), ("life", "生活", 2)]


def create_categories(apps, schema_editor):
    Category = apps.get_model("posts", "Category")
    Post = apps.get_model("posts", "Post")
    for slug, name, order in INITIAL:
        Category.objects.get_or_create(slug=slug, defaults={"name": name, "order": order})
    # Existing posts (e.g. the sample) are filed under 生活.
    Post.objects.filter(category__isnull=True).update(category=Category.objects.get(slug="life"))


class Migration(migrations.Migration):
    dependencies = [("posts", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="Category",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=40, verbose_name="名前")),
                ("slug", models.SlugField(unique=True, verbose_name="スラッグ")),
                ("order", models.PositiveIntegerField(default=0, verbose_name="並び順")),
            ],
            options={"verbose_name": "カテゴリ", "verbose_name_plural": "カテゴリ", "ordering": ["order", "id"]},
        ),
        migrations.AddField(
            model_name="post",
            name="category",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT,
                                    related_name="posts", to="posts.category", verbose_name="カテゴリ"),
        ),
        migrations.RunPython(create_categories, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="post",
            name="category",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                    related_name="posts", to="posts.category", verbose_name="カテゴリ"),
        ),
    ]
