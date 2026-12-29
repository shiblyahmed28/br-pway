"""13.8: when a purchase requisition ended. For old rows the best that is known is their last change."""

from django.db import migrations, models
from django.db.models import F


def fill(apps, schema_editor):
    ended = ("CLOSED", "REJECTED", "CANCELLED")
    apps.get_model("br_purchase", "PurchaseRequisition").objects.filter(status__in=ended).update(
        closed_at=F("updated_at")
    )


class Migration(migrations.Migration):
    dependencies = [("br_purchase", "0001_purchase_tables")]

    operations = [
        migrations.AddField(
            model_name="purchaserequisition",
            name="closed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
