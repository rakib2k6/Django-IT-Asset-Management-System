from django.db import migrations


def create_reports_permission(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")

    content_type, _ = ContentType.objects.get_or_create(
        app_label="reports",
        model="report",
    )
    Permission.objects.get_or_create(
        codename="view_reports",
        content_type=content_type,
        defaults={"name": "Can view reports"},
    )


def delete_reports_permission(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")

    content_type = ContentType.objects.filter(app_label="reports", model="report").first()
    if content_type:
        Permission.objects.filter(
            codename="view_reports",
            content_type=content_type,
        ).delete()


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(create_reports_permission, delete_reports_permission),
    ]
