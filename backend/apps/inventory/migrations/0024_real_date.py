import django.utils.timezone
from django.db import migrations, models

# What was posted before had one date only, the day it was entered. It keeps that day, also as the day it counts on: the
# returns of those months were made with it. Posted rows are append-only; the guards rest for this one statement each.
BACKFILL = """
SET CONSTRAINTS ALL IMMEDIATE;
ALTER TABLE inventory_inventorymovement DISABLE TRIGGER inventory_movement_prevent_mutation;
ALTER TABLE inventory_inventorytransaction DISABLE TRIGGER inventory_transaction_guard;
UPDATE inventory_inventorymovement SET counts_on = (posted_at AT TIME ZONE 'Asia/Dhaka')::date;
UPDATE inventory_inventorytransaction
   SET counts_on = (COALESCE(posted_at, created_at) AT TIME ZONE 'Asia/Dhaka')::date,
       real_date = (COALESCE(posted_at, created_at) AT TIME ZONE 'Asia/Dhaka')::date;
ALTER TABLE inventory_inventorymovement ENABLE TRIGGER inventory_movement_prevent_mutation;
ALTER TABLE inventory_inventorytransaction ENABLE TRIGGER inventory_transaction_guard;
"""


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_neutral_identity"),
        ("inventory", "0023_stock_state_constraints"),
        ("masterdata", "0005_uom_display_format"),
        ("organizations", "0001_initial"),
        ("warehouses", "0003_location_path_400_and_pattern_index"),
    ]

    operations = [
        migrations.AddField(
            model_name="inventorymovement",
            name="counts_on",
            field=models.DateField(default=django.utils.timezone.localdate),
        ),
        migrations.AddField(
            model_name="inventorytransaction",
            name="counts_on",
            field=models.DateField(default=django.utils.timezone.localdate),
        ),
        migrations.AddField(
            model_name="inventorytransaction",
            name="real_date",
            field=models.DateField(default=django.utils.timezone.localdate),
        ),
        migrations.AddIndex(
            model_name="inventorymovement",
            index=models.Index(fields=["warehouse", "item", "counts_on"], name="inv_mov_wh_item_day_idx"),
        ),
        migrations.RunSQL(sql=BACKFILL, reverse_sql=migrations.RunSQL.noop),
    ]
