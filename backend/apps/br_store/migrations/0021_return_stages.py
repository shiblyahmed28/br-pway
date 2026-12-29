"""13.7 (D-BR-134): unused items that come back are one paper with an answer of the In-Charge."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("br_org", "0011_names_and_states_data"),
        ("br_store", "0020_late_reason"),
        ("inventory", "0024_real_date"),
    ]

    operations = [
        migrations.AddField(
            model_name="brreturn",
            name="client_key",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddField(
            model_name="brreturn",
            name="note",
            field=models.CharField(blank=True, default="", max_length=500),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="brreturn",
            name="office",
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="br_org.office"
            ),
        ),
        migrations.AddField(
            model_name="brreturn",
            name="parts",
            field=models.JSONField(default=list),
        ),
        migrations.AddField(
            model_name="brreturn",
            name="stage",
            field=models.CharField(
                choices=[
                    ("WAITING", "Waiting for approval"),
                    ("SENT_BACK", "Sent back for correction"),
                    ("POSTED", "Taken into stock"),
                    ("REJECTED", "Rejected"),
                    ("CANCELLED", "Cancelled"),
                ],
                default="WAITING",
                max_length=10,
            ),
        ),
        migrations.AlterField(
            model_name="brreturn",
            name="document",
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="br_return",
                to="inventory.stockdocument",
            ),
        ),
        migrations.AlterField(
            model_name="brreturn",
            name="grade",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="inventory.stockgrade",
            ),
        ),
    ]
