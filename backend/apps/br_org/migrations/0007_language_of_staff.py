"""People who never chose a language get the railway's (D-BR-108); a saved choice stays."""

from django.conf import settings
from django.db import migrations


def forwards(apps, schema_editor):
    Employee = apps.get_model("br_org", "Employee")
    UserPreferences = apps.get_model("accounts", "UserPreferences")
    language = str(getattr(settings, "BR_DEFAULT_LANG", "bn"))
    users = Employee.objects.filter(user__isnull=False).values_list("user_id", flat=True).distinct()
    for user_id in list(users):
        UserPreferences.objects.get_or_create(user_id=user_id, defaults={"language": language})


class Migration(migrations.Migration):
    dependencies = [
        ("br_org", "0006_employee_pictures"),
        ("accounts", "0002_profiles_employees_preferences"),
    ]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
