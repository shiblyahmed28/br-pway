"""A store's own answers become values of the settings themselves (11.3). Copies only: `OfficeEnforcement` keeps its
rows. A value that is already there is left alone, so running it again changes nothing."""

from django.db import migrations

REASON = "Copied from the store settings (11.3)"


def copy(apps, schema_editor):
    Old = apps.get_model("br_store", "OfficeEnforcement")
    Value = apps.get_model("settings_registry", "SettingValue")
    Change = apps.get_model("settings_registry", "SettingChange")
    for row in Old.objects.select_related("office"):
        if row.office.warehouse_id is None:
            continue
        for key, answer in (
            (f"br.enforce.incharge_{row.txn_type}", row.incharge_required),
            ("br.enforce.inspection_transfer", row.inspection_required),
        ):
            if answer is None:
                continue
            target = {
                "key": key,
                "level": "WAREHOUSE",
                "organization_id": row.organization_id,
                "warehouse_id": row.office.warehouse_id,
            }
            _, made = Value.objects.get_or_create(
                **target,
                item_id=None,
                defaults={"value": answer, "created_by_id": row.created_by_id, "updated_by_id": row.updated_by_id},
            )
            if made:
                Change.objects.create(
                    **target,
                    old_value=None,
                    new_value=answer,
                    reason=row.reason or REASON,
                    created_by_id=row.updated_by_id or row.created_by_id,
                )


class Migration(migrations.Migration):
    dependencies = [
        ("br_store", "0013_resend_key"),
        ("settings_registry", "0003_settingchange"),
        ("br_org", "0007_language_of_staff"),
    ]

    operations = [migrations.RunPython(copy, migrations.RunPython.noop)]
