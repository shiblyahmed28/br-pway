"""Mobile numbers are stored as `01XXXXXXXXX` (docs/prompts, step 12.2); before it was `+8801XXXXXXXXX`."""

from django.db import migrations
from django.db.models import F, Value
from django.db.models.functions import Concat, Substr


def local(apps, schema_editor):
    rows = apps.get_model("br_org", "Employee").objects.filter(mobile__startswith="+880")
    rows.update(mobile=Substr(F("mobile"), 4))


def international(apps, schema_editor):
    rows = apps.get_model("br_org", "Employee").objects.filter(mobile__startswith="01")
    rows.update(mobile=Concat(Value("+88"), F("mobile")))


class Migration(migrations.Migration):
    dependencies = [("br_org", "0008_den_without_settings")]
    operations = [migrations.RunPython(local, international)]
