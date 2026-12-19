"""Events of the inventory app that can notify somebody (see core/notifications/registry.py). The posting service
(5.2) publishes them after commit with `organization_id` and `transaction_id`."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from core.notifications.registry import DefaultRule, EventContext, EventTypeDef, Text, register

from .models import InventoryTransaction, StockTransfer

VARIABLES = ("number", "txn_type", "warehouse_name", "organization_name", "recipient_name")
STORE_TEAM = {"roles": ["ORG_ADMIN"], "warehouse_roles": ["STORE_INCHARGE"]}


def _transaction_context(payload: Mapping[str, Any]) -> EventContext | None:
    transaction = (
        InventoryTransaction.objects.filter(
            pk=uuid.UUID(str(payload["transaction_id"])), organization_id=uuid.UUID(str(payload["organization_id"]))
        )
        .select_related("warehouse")
        .first()
    )
    if transaction is None:
        return None
    return EventContext(
        data={
            "number": transaction.number,
            "txn_type": transaction.get_txn_type_display(),
            "warehouse_name": transaction.warehouse.name_en,
        },
        warehouse_id=transaction.warehouse_id,
        link=f"/stock/transactions/{transaction.pk}",
    )


def _transfer_context(payload: Mapping[str, Any]) -> EventContext | None:
    """Told at the destination: it is the end that has something to do."""
    transfer = (
        StockTransfer.objects.filter(
            pk=uuid.UUID(str(payload["transfer_id"])), organization_id=uuid.UUID(str(payload["organization_id"]))
        )
        .select_related("source_warehouse", "destination_warehouse")
        .first()
    )
    if transfer is None:
        return None
    return EventContext(
        data={
            "number": transfer.number,
            "warehouse_name": transfer.destination_warehouse.name_en,
            "source_name": transfer.source_warehouse.name_en,
        },
        warehouse_id=transfer.destination_warehouse_id,
        link=f"/transfers/{transfer.pk}",
    )


TRANSFER_VARIABLES = ("number", "warehouse_name", "source_name", "organization_name", "recipient_name")


def _transfer_event(code: str, names: tuple[str, str], channels: tuple[str, ...], en: Text, bn: Text) -> EventTypeDef:
    return EventTypeDef(
        code=code,
        name_en=names[0],
        name_bn=names[1],
        build=_transfer_context,
        variables=TRANSFER_VARIABLES,
        default_rule=DefaultRule(channels, STORE_TEAM),
        templates={"en": en, "bn": bn},
    )


register(
    _transfer_event(
        "transfer.dispatched",
        ("Transfer dispatched", "স্থানান্তর পাঠানো হয়েছে"),
        ("IN_APP",),
        Text("On the way: {{ number }}", "{{ number }} left {{ source_name }} for {{ warehouse_name }}."),
        Text("পথে আছে: {{ number }}", "{{ number }} {{ source_name }} থেকে {{ warehouse_name }} গুদামে রওনা হয়েছে।"),
    ),
    _transfer_event(
        "transfer.received",
        ("Transfer received", "স্থানান্তর গৃহীত হয়েছে"),
        ("IN_APP",),
        Text("Received: {{ number }}", "Goods of {{ number }} were received in {{ warehouse_name }}."),
        Text("গৃহীত: {{ number }}", "{{ number }} এর মাল {{ warehouse_name }} গুদামে গৃহীত হয়েছে।"),
    ),
    _transfer_event(
        "transfer.discrepancy",
        ("Transfer short", "স্থানান্তরে ঘাটতি"),
        ("IN_APP", "EMAIL"),
        Text(
            "Short delivery: {{ number }}",
            "Not everything of {{ number }} arrived in {{ warehouse_name }}. The rest is still in transit.",
        ),
        Text(
            "ঘাটতি: {{ number }}",
            "{{ number }} এর সব মাল {{ warehouse_name }} গুদামে পৌঁছেনি। বাকিটা এখনো পথে আছে।",
        ),
    ),
)

register(
    EventTypeDef(
        code="inventory.posted",
        name_en="Stock transaction posted",
        name_bn="স্টক লেনদেন পোস্ট হয়েছে",
        build=_transaction_context,
        variables=VARIABLES,
        # One per posting: far too many to send by default. An organization switches it on for the cases it follows.
        default_rule=DefaultRule(("IN_APP",), STORE_TEAM, enabled=False),
        templates={
            "en": Text(
                "{{ txn_type }} posted: {{ number }}",
                "{{ txn_type }} {{ number }} was posted in {{ warehouse_name }}.",
            ),
            "bn": Text(
                "{{ txn_type }} পোস্ট হয়েছে: {{ number }}",
                "{{ warehouse_name }} গুদামে {{ txn_type }} {{ number }} পোস্ট করা হয়েছে।",
            ),
        },
    ),
    EventTypeDef(
        code="inventory.reversed",
        name_en="Stock transaction reversed",
        name_bn="স্টক লেনদেন বাতিল (রিভার্সাল)",
        build=_transaction_context,
        variables=VARIABLES,
        default_rule=DefaultRule(("IN_APP", "EMAIL"), STORE_TEAM),
        templates={
            "en": Text(
                "Stock transaction reversed: {{ number }}",
                "{{ txn_type }} {{ number }} in {{ warehouse_name }} was reversed. The stock it moved was put back.",
            ),
            "bn": Text(
                "স্টক লেনদেন রিভার্স হয়েছে: {{ number }}",
                "{{ warehouse_name }} গুদামের {{ txn_type }} {{ number }} রিভার্স করা হয়েছে। "
                "এর মাধ্যমে সরানো মজুত ফিরিয়ে আনা হয়েছে।",
            ),
        },
    ),
    EventTypeDef(
        code="inventory.negative_stock_warning",
        name_en="Stock went below zero",
        name_bn="মজুত শূন্যের নিচে নেমেছে",
        build=_transaction_context,
        variables=VARIABLES,
        default_rule=DefaultRule(("IN_APP", "EMAIL"), STORE_TEAM),
        templates={
            "en": Text(
                "Negative stock: {{ number }}",
                "{{ txn_type }} {{ number }} took stock below zero in {{ warehouse_name }}. This warehouse allows it; "
                "check the count.",
            ),
            "bn": Text(
                "ঋণাত্মক মজুত: {{ number }}",
                "{{ warehouse_name }} গুদামে {{ txn_type }} {{ number }} মজুত শূন্যের নিচে নামিয়েছে। এই গুদামে এটি অনুমোদিত; "
                "গণনা যাচাই করুন।",
            ),
        },
    ),
    EventTypeDef(
        code="inventory.received",
        name_en="Stock received",
        name_bn="মজুত গৃহীত হয়েছে",
        build=_transaction_context,
        variables=VARIABLES,
        default_rule=DefaultRule(("IN_APP",), STORE_TEAM, enabled=False),
        templates={
            "en": Text(
                "Stock received: {{ number }}",
                "Receipt {{ number }} added stock to {{ warehouse_name }}.",
            ),
            "bn": Text(
                "মজুত গৃহীত: {{ number }}",
                "{{ number }} রসিদের মাধ্যমে {{ warehouse_name }} গুদামে মজুত যোগ হয়েছে।",
            ),
        },
    ),
    EventTypeDef(
        code="inventory.issued",
        name_en="Stock issued",
        name_bn="মজুত প্রদান করা হয়েছে",
        build=_transaction_context,
        variables=VARIABLES,
        default_rule=DefaultRule(("IN_APP",), STORE_TEAM, enabled=False),
        templates={
            "en": Text(
                "Stock issued: {{ number }}",
                "Issue {{ number }} took stock out of {{ warehouse_name }}.",
            ),
            "bn": Text(
                "মজুত প্রদান: {{ number }}",
                "{{ number }} এর মাধ্যমে {{ warehouse_name }} গুদাম থেকে মজুত প্রদান করা হয়েছে।",
            ),
        },
    ),
    EventTypeDef(
        code="inventory.adjusted",
        name_en="Stock adjusted",
        name_bn="মজুত সমন্বয় করা হয়েছে",
        build=_transaction_context,
        variables=VARIABLES,
        default_rule=DefaultRule(("IN_APP",), STORE_TEAM),
        templates={
            "en": Text(
                "Stock adjusted: {{ number }}",
                "Adjustment {{ number }} changed stock in {{ warehouse_name }}.",
            ),
            "bn": Text(
                "মজুত সমন্বয়: {{ number }}",
                "{{ number }} সমন্বয়ে {{ warehouse_name }} গুদামের মজুত বদলেছে।",
            ),
        },
    ),
)
