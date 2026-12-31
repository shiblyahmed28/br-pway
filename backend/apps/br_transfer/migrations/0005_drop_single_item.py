"""13.6 (3 of 3): what moved to the lines leaves the order."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("br_transfer", "0004_one_line_per_order")]

    operations = [
        migrations.RemoveConstraint(
            model_name="transferorderinfo",
            name="br_transfer_order_qty_positive",
        ),
        migrations.RemoveConstraint(
            model_name="transferorderinfo",
            name="br_transfer_order_shortage_not_negative",
        ),
        migrations.RemoveField(
            model_name="transferinspection",
            name="accepted_qty",
        ),
        migrations.RemoveField(
            model_name="transferorderinfo",
            name="grade",
        ),
        migrations.RemoveField(
            model_name="transferorderinfo",
            name="item",
        ),
        migrations.RemoveField(
            model_name="transferorderinfo",
            name="pool",
        ),
        migrations.RemoveField(
            model_name="transferorderinfo",
            name="qty",
        ),
        migrations.RemoveField(
            model_name="transferorderinfo",
            name="qty_received",
        ),
        migrations.RemoveField(
            model_name="transferorderinfo",
            name="qty_returned",
        ),
        migrations.RemoveField(
            model_name="transferorderinfo",
            name="request_line",
        ),
        migrations.RemoveField(
            model_name="transferorderinfo",
            name="shortage_qty",
        ),
        migrations.RemoveField(
            model_name="transferorderinfo",
            name="shortage_reason",
        ),
    ]
