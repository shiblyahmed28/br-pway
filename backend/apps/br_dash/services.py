"""br_dash: the nightly snapshot of every store (and the backfill for seeded months). Business rules only; the
numbers on screen come from `selectors`."""

from __future__ import annotations

import calendar
import logging
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, cast
from zoneinfo import ZoneInfo

from django.db.models import Min, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.br_items.models import ReorderLevel
from apps.br_org import services as org_services
from apps.br_org.models import Office
from apps.br_reports.catalogue import Params
from apps.br_reports.ledger import ledger
from apps.inventory.models import InventoryMovement
from core.organizations.models import Organization

from .models import DailySnapshot

DHAKA = ZoneInfo("Asia/Dhaka")
logger = logging.getLogger(__name__)
ZERO = Decimal("0")
RECEIPTS = ("RECEIPT", "RETURN", "TRANSFER_RECEIVE", "TRANSFER_DISPATCH")  # a dispatch put back is a positive leg
ISSUES = ("ISSUE", "TRANSFER_DISPATCH")  # only the negative legs count (see below)


def window_start(today: date, months: int = 12) -> date:
    """The first day of the month `months - 1` months before this one (so the window holds exactly `months` months)."""
    index = today.year * 12 + today.month - 1 - (months - 1)
    return date(index // 12, index % 12 + 1, 1)


def _end_of(day: date) -> datetime:
    return datetime.combine(day + timedelta(days=1), time.min, tzinfo=DHAKA)


def _levels(organization: Organization, office: Office) -> dict[tuple[Any, Any], Decimal]:
    """The reorder level of each (item, pool) for this store: its own row, else the default for all stores."""
    levels: dict[tuple[Any, Any], Decimal] = {}
    rows = ReorderLevel.objects.filter(organization=organization).filter(Q(office__isnull=True) | Q(office=office))
    for r in rows.order_by("office_id"):  # nulls first: an office row overrides the default
        levels[(r.item_id, r.pool_id)] = r.level
    return levels


def day_movement(offices: list[Office], day: date) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Receipts and issues of one Dhaka day: quantity in, quantity out, value in, value out (all positive)."""
    inside = ledger(offices, Params()).filter(counts_on=day)
    live = inside.filter(txn__reversed_by__isnull=True)  # a reversed transaction is netted out with its reversal
    got = live.filter(txn__txn_type__in=RECEIPTS, qty_delta__gt=0).aggregate(q=Sum("qty_delta"), v=Sum("value_delta"))
    gave = live.filter(txn__txn_type__in=ISSUES, qty_delta__lt=0).aggregate(q=Sum("qty_delta"), v=Sum("value_delta"))
    cent = Decimal("0.01")
    into, out = (got["v"] or ZERO).quantize(cent), (-(gave["v"] or ZERO)).quantize(cent)
    return got["q"] or ZERO, -(gave["q"] or ZERO), into, out


def snapshot_office(office: Office, day: date, *, with_stock: bool = True) -> DailySnapshot:
    """The snapshot of one store for one day, computed from the ledger up to the end of that day. `with_stock=False`
    fills only the day's receipts and issues (the backfill does this for days that are not month ends)."""
    from apps.br_store.selectors_stock import grade_factor, grade_factor_table
    from apps.inventory.models import StockGrade

    movements = InventoryMovement.objects.filter(warehouse_id=cast(Any, office.warehouse_id))
    value, items, below, out = ZERO, 0, 0, 0
    if with_stock:
        table = grade_factor_table(office.organization)  # the master setting rules (D-BR-048 (16))
        factors = {
            g.pk: grade_factor(office.organization, g, table)
            for g in StockGrade.objects.filter(organization=office.organization)
        }
        levels = _levels(office.organization, office)
        held = (
            movements.filter(counts_on__lte=day, status__counts_as_stock=True)
            .values("item_id", "pool_id", "grade_id")
            .annotate(
                q=Sum("qty_delta"),
                v=Sum("value_delta"),
                free=Sum("qty_delta", filter=Q(status__stock_state="UNRESTRICTED")),
            )
        )
        for r in held:
            value += (r["v"] or ZERO) * factors.get(r["grade_id"], Decimal(1))
            if (r["q"] or ZERO) > 0:
                items += 1
            free = (
                r["free"] or ZERO
            )  # unrestricted, as the stock view counts it (past reservations are not recoverable)
            level = levels.get((r["item_id"], r["pool_id"]))
            if level is not None and free < level:
                below += 1
            if free <= 0:
                out += 1
    receipts, issues, receipts_value, issues_value = day_movement([office], day)
    if not with_stock:
        kept = DailySnapshot.objects.filter(office=office, day=day, has_state=True).first()
        if kept is not None:  # a real state stays: only the day's movements are refreshed
            kept.receipts_qty, kept.issues_qty = receipts, issues
            kept.receipts_value, kept.issues_value = receipts_value, issues_value
            kept.save(update_fields=["receipts_qty", "issues_qty", "receipts_value", "issues_value", "updated_at"])
            return kept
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
            "issues_qty": issues,
            "receipts_value": receipts_value,
            "issues_value": issues_value,
            "has_state": with_stock,
        },
    )
    return row


def _stores(organization: Organization) -> Any:
    # every store with a warehouse: the same set the tiles cover (`stores_in_reach`), whatever its rollout status
    return Office.objects.filter(organization=organization, warehouse__isnull=False)


CATCH_UP_DAYS = 7


def _redo_late(office: Office, day: date) -> None:
    """Papers entered in the last week that count on an earlier day changed the figures of that day and of every day
    after it: those snapshots are made again."""
    since = _end_of(day - timedelta(days=CATCH_UP_DAYS))
    late = InventoryMovement.objects.filter(
        warehouse_id=cast(Any, office.warehouse_id), posted_at__gte=since, txn__counts_on__lt=TruncDate("posted_at")
    ).aggregate(first=Min("counts_on"))["first"]
    if late is None:
        return
    for row in DailySnapshot.objects.filter(office=office, day__gte=late, day__lt=day):
        snapshot_office(office, row.day, with_stock=row.has_state)


def snapshot_all(day: date | None = None) -> int:
    """The nightly job (01:00 Dhaka): yesterday's full snapshot for every store, and the movements of any of the last
    week's days a missed run left out. One store failing is logged and does not stop the others. Safe to run twice."""
    organization = org_services.br_organization()
    day = day or (timezone.localdate() - timedelta(days=1))
    count = 0
    for office in _stores(organization).select_related("organization"):
        try:
            have = set(
                DailySnapshot.objects.filter(office=office, day__gte=day - timedelta(days=CATCH_UP_DAYS)).values_list(
                    "day", flat=True
                )
            )
            for missed in (day - timedelta(days=n) for n in range(CATCH_UP_DAYS, 0, -1)):
                if missed not in have:
                    snapshot_office(office, missed, with_stock=False)
            _redo_late(office, day)
            snapshot_office(office, day)
            count += 1
        except Exception:
            logger.exception("dashboard snapshot failed for %s", office.key)
    return count


def backfill(months: int = 12, today: date | None = None, *, force: bool = False) -> int:
    """Snapshots for the past `months`: every day gets its receipts and issues, every month end (and yesterday) the
    full state. For seeded or imported history. `force` redoes days that already have a row (after a rule changed).
    Returns the number of rows written."""
    organization = org_services.br_organization()
    today = today or timezone.localdate()
    yesterday = today - timedelta(days=1)
    first = window_start(today, months)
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
            if d in have and d != yesterday and not force:
                continue
            snapshot_office(office, d, with_stock=d in month_ends or d == yesterday)
            written += 1
    return written


__all__ = ["backfill", "snapshot_all", "snapshot_office"]
