"""13.7: what was booked before stays booked; a request from the phone nobody has answered goes back to who asked, who
sends it again to the In-Charge; a refused one stays readable as rejected. Nothing is dropped: an accepted request is
the return that was made from it."""

from django.db import migrations

AGAIN = "ফেরতের নিয়ম বদলেছে: পরিমাণ দেখে আবার পাঠান। / The rule for returns has changed: check the quantity and send again."


def forward(apps, schema_editor):
    BrReturn = apps.get_model("br_store", "BrReturn")
    Request = apps.get_model("br_store", "BrReturnRequest")
    Info = apps.get_model("br_store", "BrReqInfo")
    Line = apps.get_model("inventory", "StockDocumentLine")

    offices = dict(Info.objects.values_list("requisition_id", "office_id"))
    for row in BrReturn.objects.select_related("issue"):
        row.office_id = offices[row.requisition_id] if row.requisition_id else row.issue.office_id
        row.stage = "POSTED"
        row.parts = [
            {"pool": str(pool), "grade": str(grade), "qty": str(qty)}
            for pool, grade, qty in Line.objects.filter(document_id=row.document_id)
            .order_by("line_no")
            .values_list("pool_id", "grade_id", "qty")
        ]
        row.save(update_fields=["office", "stage", "parts"])
    for old in Request.objects.filter(made__isnull=True):
        refused = old.state == "REFUSED"
        made = BrReturn.objects.create(
            organization_id=old.organization_id,
            office_id=offices[old.requisition_id],
            requisition_id=old.requisition_id,
            line_id=old.line_id,
            qty=old.qty,
            reason=old.reason,
            stage="REJECTED" if refused else "SENT_BACK",
            note=old.comment if refused else AGAIN,
            client_key=old.client_key,
            created_by_id=old.created_by_id,
            updated_by_id=old.updated_by_id,
        )
        BrReturn.objects.filter(pk=made.pk).update(created_at=old.created_at)


class Migration(migrations.Migration):

    dependencies = [("br_store", "0021_return_stages")]

    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
