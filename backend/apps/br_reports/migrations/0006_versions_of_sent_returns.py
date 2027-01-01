"""Returns submitted before 14.4 get their version too. Its files are made from the ledger when they are first needed:
the month is locked, so they show what was submitted. What was sent before an earlier re-opening is not known any more.
"""

from django.db import migrations

SENT = ("SUBMITTED", "LOCKED", "REOPEN_REQUESTED")


def add_versions(apps, schema_editor):
    MonthlyReturn = apps.get_model("br_reports", "MonthlyReturn")
    ReturnVersion = apps.get_model("br_reports", "ReturnVersion")
    ReturnVersion.objects.bulk_create(
        ReturnVersion(
            organization_id=ret.organization_id, monthly_return=ret, number=ret.reopen_count + 1,
            checked_by_id=ret.checked_by_id, checked_at=ret.checked_at, submitted_by_id=ret.submitted_by_id,
            submitted_at=ret.submitted_at, memo_no=ret.memo_no, was_late=ret.was_late, sent_to=ret.sent_to,
        )
        for ret in MonthlyReturn.objects.filter(status__in=SENT, versions__isnull=True)
    )  # fmt: skip


class Migration(migrations.Migration):

    dependencies = [("br_reports", "0005_return_version")]

    operations = [migrations.RunPython(add_versions, migrations.RunPython.noop)]
