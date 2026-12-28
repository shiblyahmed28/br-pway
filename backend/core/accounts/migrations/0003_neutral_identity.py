import core.accounts.models
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_profiles_employees_preferences")]
    operations = [
        migrations.RenameField("user", "keycloak_sub", "external_id"),
        migrations.AlterField(
            "user",
            "external_id",
            models.CharField(default=core.accounts.models.new_external_id, max_length=64, unique=True),
        ),
    ]
