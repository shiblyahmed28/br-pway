"""br_dash: the nightly snapshot of every store (and the backfill for seeded months). Business rules only; the
numbers on screen come from `selectors`."""

from __future__ import annotations

import calendar
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.db.models import Q, Sum
from django.utils import timezone

from apps.br_items.models import ReorderLevel
from apps.br_org import services as org_services
from apps.br_org.models import Office, OfficeStatus
from apps.br_reports.catalogue import Params
from apps.br_reports.ledger import ledger
from apps.inventory.models import InventoryMovement
from core.organizations.models import Organization

from .models import DailySnapshot

DHAKA = ZoneInfo("Asia/Dhaka")
ZERO = Decimal("0")
RECEIPTS = ("RECEIPT", "RETURN", "TRANSFER_RECEIVE")
ISSUES = ("ISSUE", "TRANSFER_DISPATCH")


def _end_of(day: date) -> datetime:
    return datetime.combine(day + timedelta(days=1), time.min, tzinfo=DHAKA)


def _levels(organization: Organization, office: Office) -> dict[tuple[Any, Any], Decimal]:
    """The reorder level of each (item, pool) for this store: its own row, else the default for all stores."""
    levels: dict[tuple[Any, Any], Decimal] = {}
    rows = ReorderLevel.objects.filter(organization=organization).filter(Q(office__isnull=True) | Q(office=office))
    for r in rows.order_by("office_id"):  # nulls first: an office row overrides the default
        levels[(r.item_id, r.pool_id)] = r.level
    return levels


def snapshot_office(office: Office, day: date, *, with_stock: bool = True) -> DailySnapshot:
    """The snapshot of one store for one day, computed from the ledger up to the end of that day. `with_stock=False`
    fills only the day's receipts and issues (the backfill does this for days that are not month ends)."""
    from apps.inventory.models import StockGrade

    movements = InventoryMovement.objects.filter(warehouse_id=office.warehouse_id)
    end = _end_of(day)
    value, items, below, out = ZERO, 0, 0, 0
    if with_stock:
        factors = {g.pk: g.value_factor for g in StockGrade.objects.filter(organization=office.organization)}
        levels = _levels(office.organization, office)
        held = (
            movements.filter(posted_at__lt=end, status__counts_as_stock=True)
            .values("item_id", "pool_id", "grade_id")
            .annotate(q=Sum("qty_delta"), v=Sum("value_delta"))
        )
        for r in held:
            value += (r["v"] or ZERO) * factors.get(r["grade_id"], Decimal(1))
            qty = r["q"] or ZERO
            if qty > 0:
                items += 1
            level = levels.get((r["item_id"], r["pool_id"]))
            if level is not None and qty < level:
                below += 1
            if qty <= 0:
                out += 1
    inside = ledger([office], Params()).filter(posted_at__gte=end - timedelta(days=1), posted_at__lt=end)
    receipts = inside.filter(txn__txn_type__in=RECEIPTS, qty_delta__gt=0).aggregate(t=Sum("qty_delta"))["t"] or ZERO
    issues = inside.filter(txn__txn_type__in=ISSUES, qty_delta__lt=0).aggregate(t=Sum("qty_delta"))["t"] or ZERO
    row, _ = DailySnapshot.objects.update_or_create(
        office=office,
        day=day,
        defaults={
            "organization": office.organization,
            "value": value.quantize(Decimal("0.01")),
            "items": items,
            "below_reorder": below,
            "out_of_stock": out,
            "receipts_qty": receipts,
            "issues_qty": -issues,
        },
    )
    return row


def _stores(organization: Organization) -> Any:
    return Office.objects.filter(organization=organization, warehouse__isnull=False, status=OfficeStatus.ACTIVE)


def snapshot_all(day: date | None = None) -> int:
    """The nightly job (01:00 Dhaka): yesterday's snapshot for every active store. Safe to run twice."""
    organization = org_services.br_organization()
    day = day or (timezone.localdate() - timedelta(days=1))
    count = 0
    for office in _stores(organization).select_related("organization"):
        snapshot_office(office, day)
        count += 1
    return count


def backfill(months: int = 12, today: date | None = None) -> int:
    """Snapshots for the past `months`: every day gets its receipts and issues, every month end (and yesterday) the
    full state. For seeded or imported history. Returns the number of rows written."""
    organization = org_services.br_organization()
    today = today or timezone.localdate()
    yesterday = today - timedelta(days=1)
    first = (today.replace(day=1) - timedelta(days=31 * (months - 1))).replace(day=1)
    days: list[date] = []
    cursor = first
    while cursor <= yesterday:
        days.append(cursor)
        cursor += timedelta(days=1)
    month_ends = {date(d.year, d.month, calendar.monthrange(d.year, d.month)[1]) for d in days}
    written = 0
    for office in _stores(organization).select_related("organization"):
        have = set(DailySnapshot.objects.filter(office=office).values_list("day", flat=True))
        for d in days:
            if d in have and d != yesterday:
                continue
            snapshot_office(office, d, with_stock=d in month_ends or d == yesterday)
            written += 1
    return written


__all__ = ["backfill", "snapshot_all", "snapshot_office"]
