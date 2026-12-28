"""The real date of a direct stock out (13.3). The papers there are get the day they were posted, or written."""

from zoneinfo import ZoneInfo

import django.utils.timezone
from django.db import migrations, models

DHAKA = ZoneInfo("Asia/Dhaka")


def fill(apps, schema_editor):
    Info = apps.get_model("br_store", "BrIssueInfo")
    changed = []
    for row in Info.objects.select_related("document__transaction").iterator(chunk_size=500):
        posted = row.document.transaction.posted_at if row.document.transaction_id else None
        row.real_date = (posted or row.created_at).astimezone(DHAKA).date()
        changed.append(row)
    Info.objects.bulk_update(changed, ["real_date"], batch_size=500)


class Migration(migrations.Migration):
    dependencies = [("br_store", "0017_limits_per_post")]

    operations = [
        migrations.AddField("brissueinfo", "real_date", models.DateField(default=django.utils.timezone.localdate)),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
