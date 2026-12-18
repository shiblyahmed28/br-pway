"""Reads of the inventory app. Every query starts from the organization (invariant 11)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

from django.db import connection
from django.db.models import QuerySet

from core.organizations.models import Organization

from .models import AdjustmentReason, InventoryStatus


def statuses(organization: Organization) -> QuerySet[InventoryStatus]:
    return InventoryStatus.objects.for_org(organization)


def status_by_code(organization: Organization, code: str) -> InventoryStatus | None:
    return statuses(organization).filter(code=code).first()


def adjustment_reasons(organization: Organization, *, active_only: bool = True) -> QuerySet[AdjustmentReason]:
    rows = AdjustmentReason.objects.for_org(organization)
    return rows.filter(is_active=True) if active_only else rows


@dataclass(frozen=True)
class LedgerMismatch:
    organization_id: uuid.UUID
    warehouse_id: uuid.UUID
    location_id: uuid.UUID
    item_id: uuid.UUID
    lot_id: uuid.UUID | None
    unit_id: uuid.UUID | None
    status_id: uuid.UUID
    expected: Decimal  # the sum of the movements
    on_hand: Decimal  # what the balance says (0 when there is no row)


_MISMATCHES = """
SELECT organization_id, warehouse_id, location_id, item_id, lot_id, unit_id, status_id,
       SUM(moved) AS expected, SUM(held) AS on_hand
FROM (
    SELECT organization_id, warehouse_id, location_id, item_id, lot_id, unit_id, status_id,
           qty_delta AS moved, 0 AS held
    FROM inventory_inventorymovement
    UNION ALL
    SELECT organization_id, warehouse_id, location_id, item_id, lot_id, unit_id, status_id, 0, on_hand
    FROM inventory_inventorybalance
) AS ledger
GROUP BY organization_id, warehouse_id, location_id, item_id, lot_id, unit_id, status_id
HAVING SUM(moved) <> SUM(held)
ORDER BY organization_id, warehouse_id, location_id, item_id
"""


def ledger_mismatches() -> list[LedgerMismatch]:
    """Every balance that is not the sum of its movements, over all organizations (an operator's check). One
    statement, so it sees one consistent moment even while postings run."""
    with connection.cursor() as cursor:
        cursor.execute(_MISMATCHES)
        return [LedgerMismatch(*row) for row in cursor.fetchall()]
