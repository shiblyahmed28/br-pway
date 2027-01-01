"""The channels of docs/WORKFLOW.md (14.5): bell and push for everything, e-mail for the monthly return. The new
switches are added by the default matrix after this migration. Here the old defaults that no longer hold are switched
off. A switch the Admin has changed is left alone."""

from django.db import migrations

KEEP_EMAIL = ("br.return.submitted", "br.return.not_submitted", "br.report.scheduled", "br.user.created")


def switch_off(apps, schema_editor):
    cells = apps.get_model("br_comms", "MatrixCell").objects.filter(enabled=True, updated_by__isnull=True)
    cells.filter(channel="EMAIL").exclude(event_code__in=KEEP_EMAIL).update(enabled=False)
    cells.filter(event_code="br.stock.below_reorder", recipient_kind="OFFICE_POST:SK").update(enabled=False)


class Migration(migrations.Migration):
    dependencies = [("br_comms", "0008_sms_day")]
    operations = [migrations.RunPython(switch_off, migrations.RunPython.noop)]
