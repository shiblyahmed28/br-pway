"""Reads of the inventory app. Every query starts from the organization (invariant 11)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

from django.db import connection
from django.db.models import QuerySet

from core.organizations.models import Organization

from .models import AdjustmentReason, InventoryStatus, ItemValuation


def statuses(organization: Organization) -> QuerySet[InventoryStatus]:
    return InventoryStatus.objects.for_org(organization)


def status_by_code(organization: Organization, code: str) -> InventoryStatus | None:
    return statuses(organization).filter(code=code).first()


def adjustment_reasons(organization: Organization, *, active_only: bool = True) -> QuerySet[AdjustmentReason]:
    rows = AdjustmentReason.objects.for_org(organization)
    return rows.filter(is_active=True) if active_only else rows


@dataclass(frozen=True)
class LedgerMismatch:
    kind: str  # BALANCE, VALUATION (a pool against its movements) or LAYERS (a FIFO pool against its layers)
    organization_id: uuid.UUID
    warehouse_id: uuid.UUID | None
    location_id: uuid.UUID | None
    item_id: uuid.UUID
    lot_id: uuid.UUID | None
    unit_id: uuid.UUID | None
    status_id: uuid.UUID | None
    expected: Decimal  # quantity: the movements, or the layers
    on_hand: Decimal  # quantity: what the row says
    expected_value: Decimal
    value: Decimal


# One statement, so it sees one consistent moment even while postings run.
_MISMATCHES = """
SELECT 'BALANCE', organization_id, warehouse_id, location_id, item_id, lot_id, unit_id, status_id,
       SUM(moved) AS expected, SUM(held) AS on_hand, SUM(moved_value), SUM(held_value)
FROM (
    SELECT organization_id, warehouse_id, location_id, item_id, lot_id, unit_id, status_id,
           qty_delta AS moved, 0 AS held, value_delta AS moved_value, 0 AS held_value
    FROM inventory_inventorymovement
    UNION ALL
    SELECT organization_id, warehouse_id, location_id, item_id, lot_id, unit_id, status_id, 0, on_hand, 0, value
    FROM inventory_inventorybalance
) AS ledger
GROUP BY organization_id, warehouse_id, location_id, item_id, lot_id, unit_id, status_id
HAVING SUM(moved) <> SUM(held) OR SUM(moved_value) <> SUM(held_value)
UNION ALL
SELECT 'VALUATION', v.organization_id, v.warehouse_id, NULL, v.item_id, v.lot_id, v.unit_id, NULL,
       COALESCE(SUM(m.qty_delta), 0), v.qty, COALESCE(SUM(m.value_delta), 0), v.value
FROM inventory_itemvaluation v LEFT JOIN inventory_inventorymovement m ON m.valuation_id = v.id
GROUP BY v.id
HAVING COALESCE(SUM(m.qty_delta), 0) <> v.qty OR COALESCE(SUM(m.value_delta), 0) <> v.value OR v.value < 0
UNION ALL
-- Layers never hold more than the pool (less is possible: units that came back into a deficit carry no layer), and
-- hold exactly its value.
SELECT 'LAYERS', v.organization_id, v.warehouse_id, NULL, v.item_id, v.lot_id, v.unit_id, NULL,
       COALESCE(SUM(l.remaining_qty), 0), v.qty, COALESCE(SUM(l.remaining_value), 0), v.value
FROM inventory_itemvaluation v LEFT JOIN inventory_costlayer l ON l.valuation_id = v.id
WHERE v.method = 'FIFO'
GROUP BY v.id
HAVING COALESCE(SUM(l.remaining_value), 0) <> v.value
    OR COALESCE(SUM(l.remaining_qty), 0) > GREATEST(v.qty, 0)
ORDER BY 1, 2, 3, 4, 5
"""


def ledger_mismatches() -> list[LedgerMismatch]:
    """Every balance, pool and FIFO queue that does not agree with the movements, over all organizations (an
    operator's check)."""
    with connection.cursor() as cursor:
        cursor.execute(_MISMATCHES)
        return [LedgerMismatch(*row) for row in cursor.fetchall()]


def item_valuations(organization: Organization) -> QuerySet[ItemValuation]:
    return ItemValuation.objects.for_org(organization).select_related("item", "warehouse")
