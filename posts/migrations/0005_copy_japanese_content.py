"""Existing rows only have the original column; copy it into the new _ja
column so the Japanese text shows through modeltranslation."""

from django.db import migrations

FIELDS = {
    "Category": ["name"],
    "Audience": ["name", "tagline"],
    "Post": ["title", "summary", "body"],
    "Question": ["text", "explanation"],
    "Choice": ["text"],
}


def copy_to_ja(apps, schema_editor):
    for model_name, fields in FIELDS.items():
        Model = apps.get_model("posts", model_name)
        for obj in Model.objects.all():
            changed = []
            for f in fields:
                if not getattr(obj, f"{f}_ja") and getattr(obj, f):
                    setattr(obj, f"{f}_ja", getattr(obj, f))
                    changed.append(f"{f}_ja")
            if changed:
                obj.save(update_fields=changed)


class Migration(migrations.Migration):
    dependencies = [("posts", "0004_translations")]
    operations = [migrations.RunPython(copy_to_ja, migrations.RunPython.noop)]
