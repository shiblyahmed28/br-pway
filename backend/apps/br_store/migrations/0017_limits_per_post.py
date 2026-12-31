"""The limits of the first build were for a store and an item, whoever asked. They become limits per post (13.2): each
quantity limit is copied for all four posts of that store, so nobody may draw more or less than before. `IssueLimit`
keeps its rows. A limit in taka has no place in the new rules (docs/WORKFLOW.md, "How limits work") and is not copied;
the migration says how many there were."""

from django.db import migrations

POSTS = ("MATE", "KEYMAN", "WAYMAN", "OTHER")


def copy(apps, schema_editor, say=print):
    Old = apps.get_model("br_store", "IssueLimit")
    New = apps.get_model("br_store", "PostLimit")
    moved = made = in_taka = 0
    for row in Old.objects.filter(is_active=True):
        if row.per_issue_value is not None or row.per_month_value is not None:
            in_taka += 1
        if row.per_issue_qty is None and row.per_month_qty is None:
            continue
        moved += 1
        for post in POSTS:
            _, new = New.objects.get_or_create(
                organization_id=row.organization_id, office_id=row.office_id, post=post, employee=None,
                item_id=row.item_id, pool_id=row.pool_id, is_active=True,
                defaults={
                    "per_issue": row.per_issue_qty, "per_month": row.per_month_qty,
                    "created_by_id": row.created_by_id, "updated_by_id": row.updated_by_id,
                },
            )  # fmt: skip
            made += new
    if Old.objects.exists():
        say(
            f"\n    limits: {moved} moved as {made} limits per post; {in_taka} had an amount in taka, which is not used"
        )


class Migration(migrations.Migration):
    dependencies = [("br_store", "0016_postlimit")]

    operations = [migrations.RunPython(copy, migrations.RunPython.noop)]
