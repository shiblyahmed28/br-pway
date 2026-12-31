"""13.6 (2 of 3): every order there is becomes an order with one line. The step stops when a line is missing, before the
next one drops the old columns."""

from django.db import migrations


def copy(apps, schema_editor):
    Order = apps.get_model("br_transfer", "TransferOrderInfo")
    Line = apps.get_model("br_transfer", "TransferOrderLine")
    Inspection = apps.get_model("br_transfer", "TransferInspection")
    accepted = dict(Inspection.objects.values_list("order_id", "accepted_qty"))
    lines, orders = [], []
    for order in Order.objects.select_related("request_line").iterator(chunk_size=500):
        lines.append(
            Line(
                organization_id=order.organization_id, order=order, line_no=1, request_line_id=order.request_line_id,
                item_id=order.item_id, pool_id=order.pool_id, grade_id=order.grade_id, qty=order.qty,
                accepted_qty=accepted.get(order.pk), qty_received=order.qty_received, qty_short=order.shortage_qty,
                qty_returned=order.qty_returned, reason=order.shortage_reason,
                created_by_id=order.created_by_id, updated_by_id=order.updated_by_id,
            )
        )  # fmt: skip
        if order.request_line_id:
            order.request_id = order.request_line.request_id
            orders.append(order)
    Line.objects.bulk_create(lines, batch_size=500)
    Order.objects.bulk_update(orders, ["request"], batch_size=500)
    if Line.objects.count() != Order.objects.count():
        raise RuntimeError("An order has no line: nothing is dropped.")


class Migration(migrations.Migration):
    dependencies = [("br_transfer", "0003_order_lines")]

    operations = [migrations.RunPython(copy, migrations.RunPython.noop)]
