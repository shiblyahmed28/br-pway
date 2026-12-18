"""Reads of the inventory app. Every query starts from the organization (invariant 11)."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from dataclasses import dataclass
from decimal import Decimal

from django.db import connection
from django.db.models import Q, QuerySet

from apps.warehouses.models import Location
from core.organizations.models import Organization

from .models import (
    AdjustmentReason,
    IdentifierTarget,
    InventoryIdentifier,
    InventoryLot,
    InventoryMovement,
    InventoryStatus,
    InventoryUnit,
    ItemValuation,
)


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


def lots(organization: Organization) -> QuerySet[InventoryLot]:
    return InventoryLot.objects.for_org(organization).select_related("item").order_by("item__code", "lot_no", "id")


def units(organization: Organization) -> QuerySet[InventoryUnit]:
    return (
        InventoryUnit.objects.for_org(organization)
        .select_related("item", "lot", "parent_unit", "status", "current_warehouse", "current_location")
        .order_by("oid")
    )


def unit_history(unit: InventoryUnit, warehouse_ids: Collection[uuid.UUID] | None) -> QuerySet[InventoryMovement]:
    """The movements of one unit, oldest first; only those in `warehouse_ids` when given."""
    rows = InventoryMovement.objects.filter(organization_id=unit.organization_id, unit_id=unit.pk)
    if warehouse_ids is not None:
        rows = rows.filter(warehouse_id__in=warehouse_ids)
    return rows.select_related("txn", "warehouse", "location", "status").order_by("posted_at", "id")


def identifiers(organization: Organization) -> QuerySet[InventoryIdentifier]:
    return InventoryIdentifier.objects.for_org(organization).order_by("target_type", "value", "id")


def identifiers_in_warehouses(
    rows: QuerySet[InventoryIdentifier], organization: Organization, warehouse_ids: Collection[uuid.UUID]
) -> QuerySet[InventoryIdentifier]:
    """Items and lots, plus the units and locations of these warehouses."""
    units_there = InventoryUnit.objects.for_org(organization).filter(current_warehouse_id__in=warehouse_ids)
    places = Location.objects.filter(organization=organization, warehouse_id__in=warehouse_ids)
    return rows.filter(
        Q(target_type__in=(IdentifierTarget.ITEM, IdentifierTarget.LOT))
        | Q(target_type=IdentifierTarget.UNIT, target_id__in=units_there.values("pk"))
        | Q(target_type=IdentifierTarget.LOCATION, target_id__in=places.values("pk"))
    )
