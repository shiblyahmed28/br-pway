"""13.6: an order holds several items (1 of 3): the lines, the code, and who else was asked."""

import core.common.models
import django.db.models.deletion
import django.db.models.functions.datetime
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_neutral_identity"),
        ("br_org", "0011_names_and_states_data"),
        ("br_transfer", "0002_return_and_reporter"),
        ("inventory", "0024_real_date"),
        ("masterdata", "0005_uom_display_format"),
        ("organizations", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="TransferOrderLine",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        db_default=core.common.models.UUIDv7(), editable=False, primary_key=True, serialize=False
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), editable=False),
                ),
                (
                    "updated_at",
                    models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), editable=False),
                ),
                ("line_no", models.PositiveSmallIntegerField()),
                ("qty", models.DecimalField(decimal_places=3, max_digits=14)),
                ("accepted_qty", models.DecimalField(blank=True, decimal_places=3, max_digits=14, null=True)),
                ("qty_received", models.DecimalField(blank=True, decimal_places=3, max_digits=14, null=True)),
                ("qty_damaged", models.DecimalField(decimal_places=3, default=0, max_digits=14)),
                ("qty_short", models.DecimalField(decimal_places=3, default=0, max_digits=14)),
                ("qty_returned", models.DecimalField(decimal_places=3, default=0, max_digits=14)),
                ("reason", models.CharField(blank=True, default="", max_length=300)),
            ],
            options={
                "ordering": ["line_no"],
            },
        ),
        migrations.AddField(
            model_name="transferorderinfo",
            name="closed_by_paper",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="transferorderinfo",
            name="confirmed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="transferorderinfo",
            name="confirmed_by",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="accounts.user"
            ),
        ),
        migrations.AddField(
            model_name="transferorderinfo",
            name="otp_challenges",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="transferorderinfo",
            name="prepared_by",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="accounts.user"
            ),
        ),
        migrations.AddField(
            model_name="transferorderinfo",
            name="request",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="orders",
                to="br_transfer.transferrequest",
            ),
        ),
        migrations.AddField(
            model_name="transferrequest",
            name="passed_to",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="br_org.office"
            ),
        ),
        migrations.AddField(
            model_name="transferrequest",
            name="passed_by",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="transferorderinfo",
            name="officers_bn",
            field=models.CharField(blank=True, default="", max_length=500),
        ),
        migrations.AlterField(
            model_name="transferorderinfo",
            name="stage",
            field=models.CharField(
                choices=[
                    ("ORDERED", "Ordered"),
                    ("WAITING_DISPATCH", "Waiting for the Store In-Charge to release it"),
                    ("READY", "Ready, waiting for the code of the SSAE"),
                    ("IN_TRANSIT", "On the road"),
                    ("INSPECTION", "Being inspected"),
                    ("RECEIVED", "Received"),
                    ("SHORTAGE", "Received, a difference waits for the AEN/SAEN"),
                    ("RETURNED", "Refused at inspection and sent back to the source"),
                    ("CLOSED", "Closed"),
                    ("CANCELLED", "Cancelled"),
                ],
                default="ORDERED",
                max_length=16,
            ),
        ),
        migrations.AddField(
            model_name="transferorderline",
            name="created_by",
            field=models.ForeignKey(
                blank=True,
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="accounts.user",
            ),
        ),
        migrations.AddField(
            model_name="transferorderline",
            name="grade",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name="+", to="inventory.stockgrade"
            ),
        ),
        migrations.AddField(
            model_name="transferorderline",
            name="item",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name="+", to="masterdata.item"
            ),
        ),
        migrations.AddField(
            model_name="transferorderline",
            name="order",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE, related_name="lines", to="br_transfer.transferorderinfo"
            ),
        ),
        migrations.AddField(
            model_name="transferorderline",
            name="organization",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name="+", to="organizations.organization"
            ),
        ),
        migrations.AddField(
            model_name="transferorderline",
            name="pool",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name="+", to="inventory.stockpool"
            ),
        ),
        migrations.AddField(
            model_name="transferorderline",
            name="request_line",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="order_lines",
                to="br_transfer.transferrequestline",
            ),
        ),
        migrations.AddField(
            model_name="transferorderline",
            name="updated_by",
            field=models.ForeignKey(
                blank=True,
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="accounts.user",
            ),
        ),
        migrations.AddConstraint(
            model_name="transferorderline",
            constraint=models.UniqueConstraint(fields=("order", "line_no"), name="uniq_br_transfer_order_line"),
        ),
        migrations.AddConstraint(
            model_name="transferorderline",
            constraint=models.CheckConstraint(condition=models.Q(("qty__gt", 0)), name="br_tord_line_qty_positive"),
        ),
        migrations.AddConstraint(
            model_name="transferorderline",
            constraint=models.CheckConstraint(
                condition=models.Q(("qty_damaged__gte", 0), ("qty_returned__gte", 0), ("qty_short__gte", 0)),
                name="br_tord_line_not_negative",
            ),
        ),
    ]
