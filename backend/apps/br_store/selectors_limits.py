"""br_store: read-only queries behind the limits per post and person (docs/modules/br_store.md, "Limits")."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from django.db.models import Exists, F, OuterRef, Q, QuerySet, Sum
from django.utils import timezone

from apps.br_org.models import Employee, Office
from apps.inventory.models import InventoryMovement, ItemPool, StockDocumentLine, StockPool
from apps.workflow.models import RequisitionIssue, RequisitionLine, RequisitionState
from core.organizations.models import Organization

from .models import BrIssueInfo, BrReqInfo, BrReturn, IssueStage, LimitPost, PostLimit
from .selectors import standing
from .services_dates import counts_on

ZERO = Decimal(0)
ON_THE_WAY = (RequisitionState.APPROVED, RequisitionState.PARTIALLY_ISSUED)


def limits(organization: Organization, office: Office | None = None, *, every: bool = False) -> QuerySet[PostLimit]:
    """The limits of one store, or with no store those that hold for every store; `every`: all of them."""
    rows = PostLimit.objects.filter(organization=organization, is_active=True)
    if not every:
        rows = rows.filter(office=office)
    return rows.select_related("office", "employee", "item", "pool").order_by(
        F("office__key").asc(nulls_first=True), "employee__name_en", "post", "item__code", "pool__code", "pk"
    )


def limit_row(row: PostLimit) -> dict[str, Any]:
    person, item, pool = row.employee, row.item, row.pool
    return {
        "id": row.pk, "office": row.office.key if row.office else "", "post": row.post,
        "employee": person.pk if person else None, "employee_name_bn": person.name_bn if person else "",
        "employee_name_en": person.name_en if person else "",
        "item": item.pk if item else None, "item_code": item.code if item else "",
        "item_name_bn": item.name_bn if item else "", "item_name_en": item.name_en if item else "",
        "pool": pool.pk if pool else None, "pool_code": pool.code if pool else "",
        "per_issue": None if row.per_issue is None else str(row.per_issue),
        "per_month": None if row.per_month is None else str(row.per_month),
    }  # fmt: skip


def post_of(person: Employee | None) -> str:
    """The post whose limits hold for this person. Nobody (office use) and every other post: OTHER."""
    kind = person.staff_type if person is not None else ""
    return kind if kind in LimitPost.values else str(LimitPost.OTHER)


def rows_for(organization: Organization, office: Office, person: Employee | None) -> list[PostLimit]:
    """Every limit that can matter for this person in this store: their own and those of their post."""
    who = Q(employee__isnull=True, post=post_of(person))
    if person is not None:
        who |= Q(employee=person)
    return list(
        PostLimit.objects.filter(who, Q(office=office) | Q(office__isnull=True), organization=organization)
        .filter(is_active=True)
        .select_related("office", "pool")
    )


def pools_of(organization: Organization, items: Collection[uuid.UUID]) -> dict[uuid.UUID, list[uuid.UUID]]:
    """The categories each item may be kept in: those named for it, else all of them."""
    named: dict[uuid.UUID, list[uuid.UUID]] = {}
    for item, pool in ItemPool.objects.filter(item_id__in=items).values_list("item_id", "pool_id"):
        named.setdefault(item, []).append(pool)
    everything = list(StockPool.objects.for_org(organization).filter(is_active=True).values_list("pk", flat=True))
    return {item: named.get(item, everything) for item in items}


@dataclass(frozen=True)
class Drawn:
    """A quantity one person took, or was given approval to take, from one store. `pool` None: approved on a
    requisition and not handed out, so the category is not known yet."""

    office: uuid.UUID
    item: uuid.UUID
    pool: uuid.UUID | None
    qty: Decimal


def month_of(at: datetime | date | None) -> tuple[datetime, datetime]:
    """The calendar month of that day in Dhaka, as [start, end)."""
    day = timezone.localdate(at) if isinstance(at, datetime) else (at or timezone.localdate())
    following = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    return (
        timezone.make_aware(datetime(day.year, day.month, 1)),
        timezone.make_aware(datetime(following[0], following[1], 1)),
    )


def drawn(
    organization: Organization,
    office: Office,
    person: Employee | None,
    at: datetime | date | None = None,
    but: uuid.UUID | None = None,
) -> list[Drawn]:
    """What this person has drawn in the month of `at`, in every store, by both routes: direct stock out and
    requisitions. Papers that are approved and not collected count in the running month, papers still waiting for an
    answer do not. What came back unused is taken off the month in which it was handed out; a reversed paper counts for
    nothing. With no person: what this store used itself. `but`: the paper being looked at (document or requisition)."""
    start, end = month_of(at)
    out: list[Drawn] = []

    issues = BrIssueInfo.objects.filter(organization=organization, employee=person)
    orders = BrReqInfo.objects.filter(organization=organization)
    if person is None:
        known = Employee.objects.filter(user_id=OuterRef("requisition__requester_id"))
        issues = issues.filter(office=office)
        orders = orders.filter(~Exists(known), office=office, requester_employee__isnull=True)
    else:
        own = Q(requester_employee__isnull=True, requisition__requester_id=person.user_id)
        orders = orders.filter(Q(requester_employee=person) | own if person.user_id else Q(requester_employee=person))
    if but is not None:
        issues, orders = issues.exclude(document_id=but), orders.exclude(requisition_id=but)

    def add(rows: Any, sign: int = 1) -> None:
        for office_id, item, pool, qty in rows:
            if qty:
                out.append(Drawn(office_id, item, pool, sign * qty))

    # handed out: direct stock out, then requisitions
    posted = InventoryMovement.objects.filter(
        organization=organization, counts_on__gte=start.date(), counts_on__lt=end.date(), qty_delta__lt=0,
        txn__reversed_by__isnull=True,
    )  # fmt: skip
    direct = posted.filter(txn__document__br_issue__in=issues)
    add(
        direct.values("txn__document__br_issue__office", "item", "pool")
        .annotate(t=Sum("qty_delta"))
        .values_list("txn__document__br_issue__office", "item", "pool", "t")
        .order_by(),
        -1,
    )
    store_of = dict(orders.values_list("requisition_id", "office_id"))
    handed = {
        txn: store_of[requisition]
        for txn, requisition in RequisitionIssue.objects.filter(
            organization=organization, requisition_id__in=list(store_of), reversed_at__isnull=True
        ).values_list("transaction_id", "requisition_id")
    }
    add(
        (
            (handed[txn], item, pool, qty)
            for txn, item, pool, qty in posted.filter(txn_id__in=list(handed)).values_list(
                "txn_id", "item", "pool", "qty_delta"
            )
        ),
        -1,
    )

    # ready and not handed out: a direct stock out counts on its own day, a requisition in the running month
    ready = [
        x.pk
        for x in issues.filter(stage=IssueStage.READY).select_related("office")
        if start.date() <= counts_on(x.office, x.real_date) < end.date()
    ]
    if ready:
        lines = StockDocumentLine.objects.filter(organization=organization, document__br_issue__in=ready)
        add(lines.values_list("document__br_issue__office", "item", "pool", "qty"))
    if start <= timezone.now() < end:
        waiting = RequisitionLine.objects.filter(
            requisition_id__in=list(store_of), requisition__state__in=ON_THE_WAY
        ).values_list("requisition_id", "item", "approved_base_qty", "issued_base_qty")
        add((store_of[r], item, None, approved - issued) for r, item, approved, issued in waiting)

    # what came back unused is given back to the month it was drawn in
    back = standing(BrReturn.objects.filter(organization=organization))
    from_direct = back.filter(
        issue__in=issues, issue__document__transaction__counts_on__gte=start.date(),
        issue__document__transaction__counts_on__lt=end.date(),
    )  # fmt: skip
    add(from_direct.values_list("issue__office", "item", "document__lines__pool", "document__lines__qty"), -1)
    from_orders = back.filter(
        requisition_id__in=list(store_of), line__last_issued_at__gte=start, line__last_issued_at__lt=end
    ).values_list("requisition_id", "line__item", "document__lines__pool", "document__lines__qty")
    add(((store_of[r], item, pool, qty) for r, item, pool, qty in from_orders), -1)
    return out
