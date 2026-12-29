from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("br_store", "0023_return_stages_final")]

    operations = [
        migrations.AddField(
            model_name="auditsheet",
            name="released",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
