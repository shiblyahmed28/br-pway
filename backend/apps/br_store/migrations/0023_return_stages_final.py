"""13.7: the rules of the new return paper, and the old request table goes (its rows were moved in 0022)."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("br_store", "0022_return_stages_data")]

    operations = [
        migrations.AlterField(
            model_name="brreturn",
            name="office",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="br_org.office"),
        ),
        migrations.RemoveField(model_name="brreturn", name="grade"),
        migrations.AddIndex(
            model_name="brreturn",
            index=models.Index(fields=["office", "stage"], name="br_return_office_stage_idx"),
        ),
        migrations.AddConstraint(
            model_name="brreturn",
            constraint=models.CheckConstraint(
                condition=models.Q(("stage", "POSTED"), _negated=True) | models.Q(("document__isnull", False)),
                name="br_return_posted_has_document",
            ),
        ),
        migrations.AddConstraint(
            model_name="brreturn",
            constraint=models.UniqueConstraint(
                condition=models.Q(("client_key", ""), _negated=True),
                fields=("created_by", "client_key"),
                name="br_return_key_uniq",
            ),
        ),
        migrations.DeleteModel(name="BrReturnRequest"),
    ]
