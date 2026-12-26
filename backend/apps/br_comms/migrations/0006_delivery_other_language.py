from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("br_comms", "0005_push_device"),
    ]

    operations = [
        migrations.AddField(
            model_name="delivery",
            name="subject_alt",
            field=models.CharField(blank=True, default="", max_length=300),
        ),
        migrations.AddField(
            model_name="delivery",
            name="body_alt",
            field=models.TextField(blank=True, default=""),
        ),
    ]
