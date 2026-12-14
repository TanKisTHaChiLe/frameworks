from django.db import migrations


PERMISSIONS = {
    "view_material": "Can view материал",
    "change_material": "Can change материал",
    "archive_any_material": "Может архивировать любые материалы",
}


def create_managers(apps, schema_editor):
    database = schema_editor.connection.alias
    content_type, _ = apps.get_model("contenttypes", "ContentType").objects.using(
        database,
    ).get_or_create(app_label="materials", model="material")
    permissions = apps.get_model("auth", "Permission").objects.using(database)
    group, _ = apps.get_model("auth", "Group").objects.using(database).get_or_create(
        name="Менеджеры материалов",
    )
    group.permissions.add(*[
        permissions.get_or_create(
            content_type=content_type, codename=codename, defaults={"name": name},
        )[0]
        for codename, name in PERMISSIONS.items()
    ])


class Migration(migrations.Migration):
    dependencies = [
        ("materials", "0005_material_owner"),
    ]
    operations = [migrations.RunPython(create_managers, migrations.RunPython.noop)]
