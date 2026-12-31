# ruff: noqa: E501
"""br_store: physical stock verification (4.7).

A sheet is started for one store, all stock categories or one. The system quantity of every stock line (item, category,
condition; free stock only) is frozen on the line at the start, so later postings never change what the team counted
against; `moved` shows a line whose stock changed since. The team enters counted quantities (and a reason for every
difference), the sheet goes up the chain `br.chain.audit_adj`, and approval posts ONE core adjustment: in for a surplus,
out for a shortage, equal to the differences. Lines that were not counted, or match, post nothing."""

from __future__ import annotations

import uuid
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import F, Sum
from django.utils import timezone

from apps.br_comms.notify.services import emit
from apps.br_org.models import Office
from apps.inventory.models import (
    InventoryBalance,
    ReservationState,
    StockGrade,
    StockPool,
    StockReservation,
    TransactionType,
)
from apps.inventory.services import reservations
from apps.inventory.services.documents import adjustment, drafts
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Item
from apps.workflow import registry as workflow_registry
from apps.workflow.services import engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.digits import bangla_digits
from core.common.exceptions import InvalidState, NotFoundError
from core.common.lengths import parse_ft_in
from core.organizations.models import Organization
from core.settings_registry import services as settings_services

from . import rulebook
from .models import AuditLine, AuditSheet, AuditStage, BrIssueInfo
from .services_out import SOURCE_TYPE, Line, _allocate, _invalid, _version, _wh

AUDIT_TYPE = "br_audit"
RUN_PERM = "br.audit.run"
EDITABLE = (AuditStage.COUNTING, AuditStage.SENT_BACK)
APPROVE_PERM = "br.audit.approve"
SERIES = "br.audit"
ZERO = Decimal("0")
Q3 = Decimal("0.001")
MAX_QTY = Decimal("100000000")

POST_KIND = replace(
    adjustment.KIND,
    permission=RUN_PERM,
    txn_type=TransactionType.AUDIT_ADJUSTMENT,  # core's own type for a count difference (ledger and reports name it)
    source_doc_type="br.audit_adjustment",
    check_post=None,
    approval_type="",
)


def _record(actor: User | None, action: str, sheet: AuditSheet, organization: Organization, **after: Any) -> None:
    audit.record(actor, f"br_store.{action}", sheet, {"after": after} if after else {}, organization=organization)


def _store(organization: Organization, office: Office) -> None:
    if office.warehouse_id is None or office.organization_id != organization.pk:
        raise NotFoundError()


def free_stock(
    organization: Organization, office: Office, pool: StockPool | None = None
) -> dict[tuple[Any, ...], Decimal]:
    """Free-status stock of the store as `{(item_id, pool_id, grade_id): on hand}` (bulk items; lot and serial items are
    not counted here)."""
    rows = InventoryBalance.objects.filter(
        organization=organization,
        warehouse_id=_wh(office),
        status__code="AVAILABLE",
        lot__isnull=True,
        unit__isnull=True,
    )
    if pool is not None:
        rows = rows.filter(pool=pool)
    grouped = rows.values_list("item_id", "pool_id", "grade_id").annotate(total=Sum("on_hand"))
    return {(item, pool_id, grade): total for item, pool_id, grade, total in grouped if total and total > 0}


def _number(raw: Any, item: Item, ft_in: set[str]) -> Decimal:
    text = str(raw).strip()
    if item.base_uom.code in ft_in:
        value = parse_ft_in(text)
        if value is None:
            raise _invalid("counted", "Enter feet and inches.", "ফুট-ইঞ্চি লিখুন।", "ft_in")
    else:
        try:
            value = Decimal(text.translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")))
        except InvalidOperation:
            raise _invalid("counted", "Enter a number.", "সংখ্যা লিখুন।", "number") from None
    if not value.is_finite() or value < 0 or value >= MAX_QTY:
        raise _invalid("counted", "Enter zero or more.", "শূন্য বা তার বেশি লিখুন।", "qty_range")
    return value.quantize(Q3)


# ---------------------------------------------------------------- start
@transaction.atomic
def start(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> AuditSheet:
    """Freeze the system quantities: one line per item, category and condition that has free stock."""
    _store(organization, office)
    pool = None
    if code := str(data.get("pool") or "").strip():
        pool = StockPool.objects.for_org(organization).filter(code=code.upper(), is_active=True).first()
        if pool is None:
            raise _invalid("pool", "Unknown stock category.", "অজানা স্টক ক্যাটাগরি।", "pool")
    if AuditSheet.objects.filter(
        organization=organization, office=office, pool=pool, stage__in=[*EDITABLE, AuditStage.WAITING]
    ).exists():
        raise _invalid(
            "pool",
            "An audit of this store and category is already open.",
            "এই স্টোর ও ক্যাটাগরির যাচাই চলছে।",
            "open_exists",
        )
    stock = free_stock(organization, office, pool)
    if not stock:
        raise _invalid("pool", "There is no stock to count.", "গণনার মতো মজুদ নেই।", "no_stock")
    number = settings_services.next_number(
        organization, SERIES, timezone.localdate(), default_prefix="PV", warehouse_id=_wh(office)
    )
    try:
        with transaction.atomic():  # a second start at the same moment hits the unique index (D-BR-066)
            sheet = AuditSheet.objects.create(
                organization=organization, office=office, pool=pool, ref_no=number, team_bn=str(data.get("team", ""))[:300],
                started_at=timezone.now(), created_by=actor, updated_by=actor,
            )  # fmt: skip
    except IntegrityError:
        raise _invalid(
            "pool",
            "An audit of this store and category is already open.",
            "এই স্টোর ও ক্যাটাগরির যাচাই চলছে।",
            "open_exists",
        ) from None
    AuditLine.objects.bulk_create(
        AuditLine(
            organization=organization, sheet=sheet, item_id=item, pool_id=pool_id, grade_id=grade, system_qty=qty.quantize(Q3),
            created_by=actor, updated_by=actor,
        )
        for (item, pool_id, grade), qty in stock.items()
    )  # fmt: skip
    _record(actor, "audit.started", sheet, organization, lines=len(stock), pool=pool.code if pool else "")
    return sheet


def _sheet(organization: Organization, pk: uuid.UUID, *, lock: bool = False) -> AuditSheet:
    query = AuditSheet.objects.filter(organization=organization, pk=pk).select_related("office", "pool")
    if lock:
        query = query.select_for_update(of=("self",))
    found = query.first()
    if found is None:
        raise NotFoundError()
    return found


# ---------------------------------------------------------------- counting
@transaction.atomic
def enter_counts(actor: User, organization: Organization, pk: uuid.UUID, rows: list[dict[str, Any]]) -> AuditSheet:
    """`[{line, counted, reason}]`: the counted quantity of a line (empty clears it). A stock line that was not on the
    sheet (found stock) is added with `{item, pool, grade, counted}`; its system quantity is what the book holds now."""
    sheet = _sheet(organization, pk, lock=True)
    if sheet.stage not in EDITABLE:
        raise InvalidState()
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    by_id = {x.pk: x for x in sheet.lines.select_related("item__base_uom")}
    for row in rows:
        key = _as_uuid(row.get("line")) if row.get("line") else None
        line = by_id.get(key) if key else None
        if line is None:
            line = _add_found(actor, organization, sheet, row)
            by_id[line.pk] = line
        raw = row.get("counted")
        line.counted_qty = None if raw in (None, "") else _number(raw, line.item, ft_in)
        if "reason" in row:
            line.reason_bn = str(row.get("reason") or "").strip()[:300]
        line.updated_by = actor
        line.save()
    sheet.updated_by = actor
    sheet.save()
    return sheet


def _as_uuid(raw: Any) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(raw))
    except ValueError:
        return None


def _add_found(actor: User, organization: Organization, sheet: AuditSheet, row: dict[str, Any]) -> AuditLine:
    item = (
        Item.objects.filter(organization=organization, pk=_as_uuid(row.get("item")) or uuid.UUID(int=0))
        .select_related("base_uom")
        .first()
    )
    pool = StockPool.objects.for_org(organization).filter(code=str(row.get("pool", "")).upper(), is_active=True).first()
    grade = (
        StockGrade.objects.for_org(organization).filter(code=str(row.get("grade", "")).upper(), is_active=True).first()
    )
    if item is None or pool is None or grade is None or (sheet.pool_id and pool.pk != sheet.pool_id):
        raise _invalid("line", "Unknown line.", "অজানা লাইন।", "no_line")
    if sheet.lines.filter(item=item, pool=pool, grade=grade).exists():
        raise _invalid("line", "This line is already on the sheet.", "লাইনটি শিটে আছে।", "duplicate")
    book = free_stock(organization, sheet.office, pool).get((item.pk, pool.pk, grade.pk), ZERO)
    return AuditLine.objects.create(
        organization=organization, sheet=sheet, item=item, pool=pool, grade=grade, system_qty=book.quantize(Q3),
        created_by=actor, updated_by=actor,
    )  # fmt: skip


def differences(sheet: AuditSheet) -> list[AuditLine]:
    """The counted lines whose quantity is not the system quantity."""
    return [
        x
        for x in sheet.lines.select_related("item", "pool", "grade").order_by("item__code")
        if x.counted_qty is not None and x.counted_qty != x.system_qty
    ]


def moved(organization: Organization, sheet: AuditSheet) -> dict[uuid.UUID, Decimal]:
    """Lines whose stock changed after the count started: `{line id: current on hand}`. The sheet is judged against
    its own snapshot; this is the warning that tells the team to recount."""
    if sheet.stage not in (*EDITABLE, AuditStage.WAITING):
        return {}
    now = free_stock(organization, sheet.office, sheet.pool)
    out: dict[uuid.UUID, Decimal] = {}
    for line in sheet.lines.all():
        current = now.get((line.item_id, line.pool_id, line.grade_id), ZERO).quantize(Q3)
        if current != line.system_qty:
            out[line.pk] = current
    return out


def _writers(sheet: AuditSheet) -> frozenset[uuid.UUID]:
    """Who started the count, who sent it and everybody who wrote a quantity on it."""
    counted = sheet.lines.filter(counted_qty__isnull=False).values_list("updated_by_id", flat=True).distinct()
    return rulebook.writers(sheet.created_by_id, sheet.updated_by_id, *counted)


# ---------------------------------------------------------------- submit
@transaction.atomic
def submit(actor: User, organization: Organization, pk: uuid.UUID) -> AuditSheet:
    sheet = _sheet(organization, pk, lock=True)
    if sheet.stage not in EDITABLE:
        raise InvalidState()
    lines = list(sheet.lines.all())
    if not any(x.counted_qty is not None for x in lines):
        raise _invalid("lines", "Enter at least one counted quantity.", "অন্তত একটি গণনা লিখুন।", "nothing_counted")
    diff = differences(sheet)
    missing = [x for x in diff if not x.reason_bn]
    if missing:
        raise _invalid(
            "lines",
            f"{len(missing)} differences have no reason.",
            f"{bangla_digits(str(len(missing)))}টি পার্থক্যের কারণ নেই।",
            "reason_required",
        )
    changed = moved(organization, sheet)
    stale = [x for x in diff if x.pk in changed]
    if stale:
        raise _invalid(
            "lines", f"Stock moved on {len(stale)} counted lines since the count started: recount them.",
            f"গণনা শুরুর পর {bangla_digits(str(len(stale)))}টি লাইনে মজুদ বদলেছে: আবার গুনুন।", "stock_moved",
        )  # fmt: skip
    sheet.submitted_at, sheet.updated_by = timezone.now(), actor
    if not diff:  # everything matches: nothing to adjust, nothing to approve
        sheet.stage = AuditStage.POSTED
        sheet.save()
        _record(actor, "audit.closed_clean", sheet, organization)
        return sheet
    sheet.stage = AuditStage.WAITING
    sheet.save()
    instance = rulebook.ask(actor, organization, "count", sheet.office, sheet.pk, written_by=_writers(sheet))
    assert instance is not None  # a difference always has a step
    _record(actor, "audit.submitted", sheet, organization, differences=len(diff))
    emit(
        "br.audit.submitted", office=sheet.office, actor=actor, ref=("br_store.audit", str(sheet.pk)),
        context={"approver_user_ids": [str(u) for u in instance.waiting_on], "office": sheet.office.display_code, "no": sheet.ref_no},
    )  # fmt: skip
    return sheet


def _avg_cost(organization: Organization, office: Office, line: AuditLine) -> Decimal:
    rows = InventoryBalance.objects.filter(
        organization=organization,
        warehouse_id=_wh(office),
        item=line.item_id,
        pool=line.pool_id,
        grade=line.grade_id,
        on_hand__gt=0,
    )
    on_hand = sum((x.on_hand for x in rows), ZERO)
    value = sum((x.value for x in rows), ZERO)
    return (value / on_hand) if on_hand > 0 else ZERO


def _in_place(organization: Organization, office: Office, line: AuditLine) -> uuid.UUID:
    """Where found stock goes: the place that already holds this item, else the store's receiving place."""
    from apps.warehouses.models import Location, SystemLocation

    held = (
        InventoryBalance.objects.filter(
            organization=organization, warehouse_id=_wh(office), item=line.item_id, on_hand__gt=0
        )
        .order_by("-on_hand")
        .values_list("location_id", flat=True)
        .first()
    )
    if held:
        return uuid.UUID(str(held))
    place = Location.objects.filter(warehouse_id=str(office.warehouse_id), system_type=SystemLocation.RECEIVING).first()
    if place is None:
        raise _invalid("lines", "The store has no receiving place.", "স্টোরে গ্রহণ স্থান নেই।", "no_place")
    return uuid.UUID(str(place.pk))


def _free_up(
    actor: Any, organization: Organization, sheet: AuditSheet, line: AuditLine, need: Decimal
) -> list[dict[str, str]]:
    """The team found less than is even free: the difference lies in what is held for papers that wait. Their hold ends,
    the newest first, until the loss can be written down. The papers stay open: a requisition holds stock again as soon
    as there is some, a stock out takes what is free when it goes out. Returns the papers, for the sheet."""
    stock = {
        "organization": organization, "warehouse_id": _wh(sheet.office), "item_id": line.item_id, "pool_id": line.pool_id,
        "grade_id": line.grade_id, "status__code": "AVAILABLE", "lot": None, "unit": None,
    }  # fmt: skip
    have = InventoryBalance.objects.filter(**stock).aggregate(t=Sum(F("on_hand") - F("reserved")))["t"] or ZERO
    ended = []
    for hold in StockReservation.objects.filter(**stock, state=ReservationState.ACTIVE).order_by("-created_at", "-pk"):
        if have >= need:
            break
        reservations.release(actor, organization, hold.pk)
        have += hold.qty - hold.used
        ended.append({"type": hold.source_doc_type, "id": str(hold.source_doc_id or ""), "item_code": line.item.code,
                      "number": _held_for(organization, hold)})  # fmt: skip
    return ended


def _held_for(organization: Organization, hold: StockReservation) -> str:
    """What people call the paper: the number of a requisition, or who gets the items of a stock out."""
    if hold.source_doc_type == "workflow.requisition":
        return str(hold.remarks)
    if hold.source_doc_type == SOURCE_TYPE:
        info = BrIssueInfo.objects.filter(organization=organization, document_id=hold.source_doc_id).select_related("employee").first()  # fmt: skip
        return info.employee.name_bn if info is not None and info.employee is not None else ""
    return ""


def _came_back(
    organization: Organization, office: Office, line: AuditLine, gap: Decimal, statuses: drafts.Statuses
) -> list[drafts.DocumentLine]:
    """Before 13.7 unused items came back into the state "returned", which nobody could issue from (CO-253). They lie on
    the shelf, so a count finds them as surplus: they leave that state as they become free stock, and are not in the
    book twice."""
    out: list[drafts.DocumentLine] = []
    rows = InventoryBalance.objects.select_for_update().filter(
        organization=organization, warehouse_id=_wh(office), status__code="RETURNED", item_id=line.item_id,
        pool_id=line.pool_id, grade_id=line.grade_id, on_hand__gt=0, lot__isnull=True, unit__isnull=True,
    )  # fmt: skip
    for row in rows.order_by("id"):
        take = min(row.on_hand, gap)
        if take <= 0:
            break
        gap -= take
        out.append(
            drafts.DocumentLine(
                item_id=line.item_id, qty=take, location_id=row.location_id, status_id=statuses.get(None, "RETURNED").pk,
                direction="OUT", pool_id=line.pool_id, grade_id=line.grade_id, remarks=line.reason_bn[:200],
            )
        )  # fmt: skip
    return out


def _on_approved(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    sheet = _sheet(organization, pk, lock=True)
    if sheet.stage != AuditStage.WAITING:
        return
    owner = rulebook.posts_as(sheet.created_by, sheet.office, RUN_PERM)
    statuses = drafts.Statuses(organization)
    available = statuses.get(None, "AVAILABLE").pk
    doc_lines: list[drafts.DocumentLine] = []
    released: list[dict[str, str]] = []
    for line in differences(sheet):
        assert line.counted_qty is not None
        gap = line.counted_qty - line.system_qty
        if gap > 0:
            doc_lines += _came_back(organization, sheet.office, line, gap, statuses)
            doc_lines.append(
                drafts.DocumentLine(
                    item_id=line.item_id,
                    qty=gap,
                    location_id=_in_place(organization, sheet.office, line),
                    status_id=available,
                    direction="IN",
                    pool_id=line.pool_id,
                    grade_id=line.grade_id,
                    unit_cost=_avg_cost(organization, sheet.office, line).quantize(Decimal("0.000001")),
                    remarks=line.reason_bn[:200],
                )
            )
        else:
            released += _free_up(actor, organization, sheet, line, -gap)
            for place, qty, _cost in _allocate(
                organization, sheet.office, Line(line.item, line.pool, line.grade, -gap)
            ):
                doc_lines.append(
                    drafts.DocumentLine(
                        item_id=line.item_id,
                        qty=qty,
                        location_id=place.pk,
                        status_id=available,
                        direction="OUT",
                        pool_id=line.pool_id,
                        grade_id=line.grade_id,
                        remarks=line.reason_bn[:200],
                    )
                )
    document = drafts.create(
        POST_KIND, owner, organization, _wh(sheet.office), {"reason_code": "COUNT_CORRECTION", "reference_no": sheet.ref_no, "remarks": f"Physical audit {sheet.ref_no}"}, doc_lines
    )  # fmt: skip
    drafts.post(POST_KIND, owner, organization, document.pk, _version(document.pk), f"br-audit-{pk.hex}")
    sheet.adjustment, sheet.stage, sheet.updated_by, sheet.released = document, AuditStage.POSTED, actor, released
    sheet.save()
    _record(actor, "audit.adjusted", sheet, organization, comment=comment, lines=len(doc_lines), holds_ended=released)


def _closed(stage: str, action: str) -> Any:
    def done(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
        sheet = _sheet(organization, pk, lock=True)
        if sheet.stage != AuditStage.WAITING:
            return
        sheet.stage, sheet.note, sheet.updated_by = stage, comment[:500], actor
        sheet.save()
        _record(actor, action, sheet, organization, comment=comment)

    return done


@transaction.atomic
def cancel(actor: User, organization: Organization, pk: uuid.UUID) -> AuditSheet:
    sheet = _sheet(organization, pk, lock=True)
    if sheet.stage not in (*EDITABLE, AuditStage.WAITING):
        raise InvalidState()
    if sheet.stage == AuditStage.WAITING:
        engine.withdraw(actor, organization, AUDIT_TYPE, pk)
    sheet.stage, sheet.updated_by = AuditStage.CANCELLED, actor
    sheet.save()
    _record(actor, "audit.cancelled", sheet, organization)
    return sheet


# ---------------------------------------------------------------- approval wiring
def _load(organization: Organization, pk: uuid.UUID) -> workflow_registry.DocumentInfo | None:
    sheet = (
        AuditSheet.objects.filter(organization=organization, pk=pk)
        .select_for_update(of=("self",))
        .select_related("office")
        .first()
    )
    if sheet is None:
        return None
    return workflow_registry.DocumentInfo(
        number=sheet.ref_no, title=f"Physical audit {sheet.office.display_code}", version=1,
        open_for_approval=sheet.stage == AuditStage.WAITING, warehouse_id=_wh(sheet.office),
        requester_id=sheet.updated_by_id or sheet.created_by_id, authors=_writers(sheet),
    )  # fmt: skip


def register() -> None:
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=AUDIT_TYPE, name_en="Physical audit adjustment", name_bn="মজুদ যাচাই সমন্বয়", approve_permission=APPROVE_PERM,
            submit_permission=RUN_PERM, load=_load, on_approved=_on_approved,
            on_rejected=_closed(AuditStage.REJECTED, "audit.rejected"), on_returned=_closed(AuditStage.SENT_BACK, "audit.sent_back"),
            link=lambda pk: f"/br/approvals?id={pk}", announces_outcome=False,
        )
    )  # fmt: skip
