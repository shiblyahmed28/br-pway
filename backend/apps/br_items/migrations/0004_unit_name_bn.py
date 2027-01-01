from django.db import migrations

OLD, NEW = "টা (nos)", "টি"


def forward(apps, schema_editor):
    """BR papers are in Bangla only (CO-255). A name the Admin typed stays."""
    apps.get_model("masterdata", "UOM").objects.filter(code="NOS", name_bn=OLD).update(name_bn=NEW)


class Migration(migrations.Migration):
    dependencies = [("br_items", "0003_opening_stock"), ("masterdata", "0005_uom_display_format")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
