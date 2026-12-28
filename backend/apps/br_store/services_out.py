# ruff: noqa: E501
"""br_store: direct stock out (4.2). A gang member asks by phone; the store issues straight from its stock.

The core stock document (`inventory.StockDocument`, kind STOCK_OUT) carries the lines; `BrIssueInfo` carries what BR adds.
The flow: draft (stock held back by reservations) -> submit -> [Store In-Charge approves, when enforced] -> lines over
their limit move to a child document that goes up the tier chain, the rest wait for the OTP -> confirm (code right)
posts through core's posting service with a challan number from the series `br.challan`.
Never post without the OTP when `br.otp.direct_out_enabled` is on. Every stock change is core's posting or reservation
service."""

from __future__ import annotations

import logging
import uuid
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from typing import Any, cast

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.br_comms import otp as otp_service
from apps.br_comms.notify.services import emit
from apps.br_org import selectors as org_selectors
from apps.br_org.models import Employee, Gang, Office
from apps.br_org.rules import setting
from apps.inventory import selectors as inventory_selectors
from apps.inventory.models import (
    DocumentState,
    InventoryBalance,
    ItemPool,
    ReservationState,
    StockDocument,
    StockGrade,
    StockPool,
    StockReservation,
)
from apps.inventory.services import reservations
from apps.inventory.services.documents import drafts, stock_out
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata import services as masterdata_services
from apps.masterdata.models import Item, Party, PartyType, Tracking
from apps.workflow import registry as workflow_registry
from apps.workflow import selectors as workflow_selectors
from apps.workflow.models import ApprovalInstance, InstanceStatus
from apps.workflow.services import engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.digits import bangla_digits
from core.common.exceptions import InvalidState, NotFoundError, PermissionDeniedError, ValidationFailed
from core.common.lengths import parse_ft_in
from core.organizations.models import Organization
from core.settings_registry import services as settings_services

from . import policy, rulebook, selectors
from .models import BrIssueInfo, IssueStage, ReceiverKind, ReceiverParty, RequestVia, WorkType

logger = logging.getLogger(__name__)

SOURCE_TYPE = "br.direct_out"
INCHARGE_TYPE = "br_direct_out_incharge"
TIER_TYPE = "br_direct_out_tier"
SERIES = "br.challan"
ISSUE = "br.store.issue"
INCHARGE_APPROVE = "br.store.approve"
TIER_APPROVE = "br.issue.approve"
SIDES = ("Up", "Down", "Yard")
MAX_QTY = Decimal(10) ** 11
OPEN_STAGES = (IssueStage.DRAFT, IssueStage.WAITING_INCHARGE, IssueStage.WAITING_TIER, IssueStage.READY)
ZERO = Decimal(0)


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


# ---------------------------------------------------------------- the core document kind
def _posting_line(actor: User, organization: Organization, document: StockDocument, number: int, line: Any) -> Any:
    """The core issue line, naming the reservation that holds its stock (so the hold is consumed, not blocking)."""
    base = stock_out.posting_line_out(actor, organization, document, number, line)
    held = StockReservation.objects.filter(
        organization=organization, source_doc_type=SOURCE_TYPE, source_doc_id=document.pk,
        state=ReservationState.ACTIVE, remarks=f"line:{line.line_no}",
    ).first()  # fmt: skip
    return replace(base, reservation_id=held.pk if held else None)


KIND = replace(stock_out.KIND, permission=ISSUE, source_doc_type=SOURCE_TYPE, posting_line=_posting_line)


# ---------------------------------------------------------------- reading the request
def _store(organization: Organization, office: Office) -> Office:
    if office.warehouse_id is None or office.organization_id != organization.pk:
        raise NotFoundError()
    return office


def _quantity(item: Item, raw: Any, ft_in: set[str]) -> Decimal:
    text = str(raw).strip()
    if item.base_uom.code in ft_in:
        value = parse_ft_in(text)
        if value is None:
            raise ValueError("ft_in")
    else:
        try:
            value = Decimal(text.translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")))
        except InvalidOperation:
            raise ValueError("number") from None
    if not value.is_finite() or value <= 0:
        raise ValueError("qty_positive")
    if value >= MAX_QTY:
        raise ValueError("too_big")
    return value.quantize(Decimal("0.001"))


LINE_MESSAGES = {
    "number": ("Enter a number.", "সংখ্যা লিখুন।"),
    "ft_in": ("Enter feet and inches, like 712'-6\"", "ফুট-ইঞ্চি লিখুন, যেমন ৭১২'-৬\""),
    "qty_positive": ("The quantity is above zero.", "পরিমাণ শূন্যের বেশি হতে হবে।"),
    "too_big": ("The number is too large.", "সংখ্যাটি অনেক বড়।"),
    "no_item": ("Item not found.", "আইটেম পাওয়া যায়নি।"),
    "item_disabled": ("This item is switched off for this office.", "এই অফিসের জন্য আইটেমটি বন্ধ।"),
    "pool": ("Unknown stock category.", "অজানা স্টক ক্যাটাগরি।"),
    "grade": ("Unknown grade.", "অজানা গ্রেড।"),
    "pool_not_allowed": ("This item cannot be held in that stock category.", "এই আইটেম ওই ক্যাটাগরিতে রাখা যায় না।"),
    "tracked_item": ("Lot or serial items are not issued here.", "লট বা সিরিয়াল আইটেম এখানে ইস্যু হয় না।"),
    "duplicate": ("The same item, category and grade is on two lines.", "একই আইটেম, ক্যাটাগরি ও গ্রেড দুই লাইনে আছে।"),
    "insufficient_stock": ("Not enough stock.", "পর্যাপ্ত মজুদ নেই।"),
}


class Line:
    """One line as the store keeper entered it, checked."""

    def __init__(self, item: Item, pool: StockPool, grade: StockGrade, qty: Decimal) -> None:
        self.item, self.pool, self.grade, self.qty = item, pool, grade, qty


def _read_lines(organization: Organization, office: Office, rows: list[dict[str, Any]]) -> list[Line]:
    """Every line checked; a wrong one names its row and nothing is made."""
    if not rows or len(rows) > 200:
        raise _invalid("lines", "A document has 1 to 200 lines.", "লাইন সংখ্যা ১ থেকে ২০০।", "out_of_range")
    items = {
        i.pk: i
        for i in Item.objects.filter(
            organization=organization, pk__in={_uuid(r.get("item")) for r in rows if r.get("item")}
        ).select_related("base_uom")
    }
    pools = {p.code: p for p in StockPool.objects.for_org(organization).filter(is_active=True)}
    grades = {g.code: g for g in StockGrade.objects.for_org(organization).filter(is_active=True)}
    allowed: dict[uuid.UUID, set[uuid.UUID]] = {}
    for item_id, pool_id in ItemPool.objects.filter(organization=organization, item_id__in=list(items)).values_list(
        "item_id", "pool_id"
    ):
        allowed.setdefault(item_id, set()).add(pool_id)
    from apps.br_items.models import ItemOfficeSetting

    off = set(
        ItemOfficeSetting.objects.filter(organization=organization, office=office, is_enabled=False).values_list(
            "item_id", flat=True
        )
    )
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    lines: list[Line] = []
    errors: list[tuple[int, str, str]] = []
    seen: set[tuple[Any, ...]] = set()
    for number, row in enumerate(rows, start=1):
        item = items.get(_uuid(row.get("item")))
        pool, grade = pools.get(str(row.get("pool", "")).upper()), grades.get(str(row.get("grade", "")).upper())
        code, field = "", ""
        if item is None:
            code, field = "no_item", "item"
        elif item.pk in off:
            code, field = "item_disabled", "item"
        elif item.tracking_mode != Tracking.BULK:
            code, field = "tracked_item", "item"
        elif pool is None:
            code, field = "pool", "pool"
        elif grade is None:
            code, field = "grade", "grade"
        elif allowed.get(item.pk) and pool.pk not in allowed[item.pk]:
            code, field = "pool_not_allowed", "pool"
        if not code:
            assert item is not None and pool is not None and grade is not None
            try:
                qty = _quantity(item, row.get("qty"), ft_in)
            except ValueError as error:
                code, field = str(error), "qty"
            else:
                key = (item.pk, pool.pk, grade.pk)
                if key in seen:
                    code, field = "duplicate", "item"
                seen.add(key)
                lines.append(Line(item, pool, grade, qty))
        if code:
            errors.append((number, field, code))
    if errors:
        # the message names the first wrong line and why; the details have them all
        first, _, why = errors[0]
        more = len(errors) - 1
        en, bn = LINE_MESSAGES[why]
        raise ValidationFailed(
            f"Line {first}: {en}" + (f" ({more} more wrong)" if more else ""),
            message_bn=bangla_digits(f"লাইন {first}: ") + bn + (bangla_digits(f" (আরও {more}টি লাইন ভুল)") if more else ""),
            details=[{"field": f"lines[{n}].{f}", "code": c, "message": LINE_MESSAGES[c][0]} for n, f, c in errors],
        )  # fmt: skip
    return lines


def _uuid(raw: Any) -> uuid.UUID:
    """The id as entered; one that is no id becomes the nil id, which names nothing."""
    try:
        return uuid.UUID(str(raw))
    except ValueError:
        return uuid.UUID(int=0)


def _version(pk: uuid.UUID) -> str:
    """The document's version now (we hold its row, so nobody else changes it): core's `If-Match` check is for browsers."""
    return str(StockDocument.objects.values_list("version", flat=True).get(pk=pk))


def _wh(office: Office) -> uuid.UUID:
    return cast(uuid.UUID, office.warehouse_id)


def _receiver(
    organization: Organization, office: Office, data: dict[str, Any]
) -> tuple[str, Employee | None, Gang | None]:
    kind = str(data.get("kind", ""))
    if kind not in ReceiverKind.values:
        raise _invalid("receiver.kind", "Choose who receives it.", "কে গ্রহণ করবেন তা বেছে নিন।", "required")
    if kind == ReceiverKind.OFFICE_USE:
        return kind, None, None
    employee = (
        Employee.objects.filter(organization=organization, pk=_uuid(data.get("employee")), is_active=True)
        .select_related("gang")
        .first()
    )
    if employee is None:
        raise _invalid(
            "receiver.employee", "Choose the person who receives it.", "যিনি গ্রহণ করবেন তাকে বেছে নিন।", "required"
        )
    gang = None
    if kind == ReceiverKind.GANG_MEMBER:
        gang = employee.gang
        if gang is None or gang.office_id != office.pk:
            raise _invalid(
                "receiver.employee",
                "This person is not in a gang of this store.",
                "এই ব্যক্তি এই স্টোরের কোনো গ্যাংয়ে নেই।",
                "not_in_gang",
            )
    return kind, employee, gang


def _receiver_party(
    actor: User, organization: Organization, office: Office, kind: str, employee: Employee | None
) -> Party:
    """The core party that stands for the receiver, made on first use."""
    if employee is None:
        return masterdata_services.party_for(office.org_unit, organization=organization, actor=actor)
    found = ReceiverParty.objects.filter(organization=organization, employee=employee).select_related("party").first()
    if found:
        return found.party
    party = Party.objects.create(
        organization=organization, party_type=PartyType.EXTERNAL_PERSON, name_en=employee.name_en, name_bn=employee.name_bn,
        phone=employee.mobile or "", created_by=actor, updated_by=actor,
    )  # fmt: skip
    ReceiverParty.objects.create(
        organization=organization, employee=employee, party=party, created_by=actor, updated_by=actor
    )
    return party


def _work(organization: Organization, kind: str, data: dict[str, Any]) -> dict[str, Any]:
    work_type = WorkType.objects.filter(
        organization=organization, pk=_uuid(data.get("work_type")), is_active=True
    ).first()
    if work_type is None:
        raise _invalid("work.work_type", "Choose what the material is for.", "কী কাজে মাল তা বেছে নিন।", "required")
    sides = [str(s) for s in (data.get("line_side") or [])]
    if any(s not in SIDES for s in sides):
        raise _invalid(
            "work.line_side", "The line side is Up, Down or Yard.", "লাইনের দিক আপ, ডাউন বা ইয়ার্ড।", "bad_side"
        )
    description = str(data.get("description", "")).strip()
    if not description and kind != ReceiverKind.OFFICE_USE:
        raise _invalid("work.description", "Say what work it is issued for.", "কোন কাজে ইস্যু তা লিখুন।", "required")
    km = {}
    for name in ("km_from", "km_to"):
        raw = data.get(name)
        try:
            value = None if raw in (None, "") else Decimal(str(raw)).quantize(Decimal("0.001"))
            if value is not None and (not value.is_finite() or value < 0):
                raise InvalidOperation
            km[name] = value
        except InvalidOperation:
            raise _invalid(f"work.{name}", "Enter a number.", "সংখ্যা লিখুন।") from None
    if km["km_from"] is not None and km["km_to"] is not None and km["km_from"] > km["km_to"]:
        raise _invalid("work.km_to", "Km to is not below km from.", "কিমি-এর শেষ শুরুর আগে হতে পারে না।", "km_order")
    recovery = data.get("expected_recovery_qty")
    try:
        recovery_qty = None if recovery in (None, "") else Decimal(str(recovery)).quantize(Decimal("0.001"))
        if recovery_qty is not None and (not recovery_qty.is_finite() or recovery_qty < 0):
            raise InvalidOperation
    except InvalidOperation:
        raise _invalid("work.expected_recovery_qty", "Enter a number.", "সংখ্যা লিখুন।") from None
    return {
        "work_type": work_type, "line_side": sides, "work_desc_bn": description,
        "expects_recovery": bool(data.get("expects_recovery")), "expected_recovery_qty": recovery_qty, **km,
    }  # fmt: skip


# ---------------------------------------------------------------- stock: where it is, what a line is worth
def _allocate(organization: Organization, office: Office, line: Line) -> list[tuple[Any, Decimal, Decimal]]:
    """The places that hold the stock: `(location, qty, unit cost)` chunks, the fullest place first. 422 when the free
    stock (on hand less what is held back) is short."""
    balances = (
        InventoryBalance.objects.filter(
            organization=organization, warehouse_id=_wh(office), item=line.item, pool=line.pool,
            grade=line.grade, status__code="AVAILABLE", lot__isnull=True, unit__isnull=True,
        ).select_related("location").order_by("-on_hand", "location__code")
    )  # fmt: skip
    remaining, chunks = line.qty, []
    for balance in balances:
        free = balance.on_hand - balance.reserved
        if free <= 0:
            continue
        take = min(free, remaining)
        cost = (balance.value / balance.on_hand) if balance.on_hand > 0 else ZERO
        chunks.append((balance.location, take.quantize(Decimal("0.001")), cost))
        remaining -= take
        if remaining <= 0:
            return chunks
    raise ValidationFailed(
        "Not enough stock.", message_bn="পর্যাপ্ত মজুদ নেই।",
        details=[{"field": "lines", "code": "insufficient_stock", "message": f"{line.item.code}: short by {remaining.normalize()}"}],
    )  # fmt: skip


def _document_lines(organization: Organization, office: Office, lines: list[Line]) -> list[drafts.DocumentLine]:
    out = []
    for line in lines:
        for location, qty, _ in _allocate(organization, office, line):
            out.append(
                drafts.DocumentLine(
                    item_id=line.item.pk, qty=qty, location_id=location.pk, pool_id=line.pool.pk, grade_id=line.grade.pk
                )
            )
    return out


def _hold(actor: User, organization: Organization, document: StockDocument) -> None:
    """Keep the stock of every line back for this document (BR rule 3)."""
    holds = []
    stored = list(document.lines.order_by("line_no"))
    for line in stored:
        holds.append(
            reservations.Hold(
                location_id=cast(uuid.UUID, line.location_id),
                item_id=line.item_id,
                qty=line.qty,
                pool_id=line.pool_id,
                grade_id=line.grade_id,
            )
        )
    for line, one in zip(stored, holds, strict=True):
        reservations.reserve(
            actor,
            organization,
            [one],
            source_doc_type=SOURCE_TYPE,
            source_doc_id=document.pk,
            remarks=f"line:{line.line_no}",
        )


def _release(actor: User | None, organization: Organization, document: StockDocument) -> None:
    reservations.release_for(actor, organization, SOURCE_TYPE, document.pk)


# ---------------------------------------------------------------- the limits of the lines
def line_checks(organization: Organization, office: Office, document: StockDocument) -> list[dict[str, Any]]:
    """One entry per item and category on the document: the limit check of what is asked (BR rule 5)."""
    grouped: dict[tuple[uuid.UUID, uuid.UUID], dict[str, Any]] = {}
    for line in document.lines.select_related("item", "pool"):
        entry = grouped.setdefault(
            (line.item_id, line.pool_id),
            {"item": line.item, "pool": line.pool, "qty": ZERO, "value": ZERO, "line_nos": [], "cost_known": True},
        )
        entry["qty"] += line.qty
        entry["line_nos"].append(line.line_no)
        balance = InventoryBalance.objects.filter(
            organization=organization, warehouse_id=_wh(office), location_id=cast(uuid.UUID, line.location_id), item_id=line.item_id,
            pool_id=line.pool_id, grade_id=line.grade_id, status__code="AVAILABLE",
        ).first()  # fmt: skip
        if balance is not None and balance.on_hand > 0 and balance.value > 0:
            entry["value"] += line.qty * (balance.value / balance.on_hand)
        else:
            entry["cost_known"] = False
    rows = {key: policy.limit_row(office, e["item"].pk, e["pool"].pk) for key, e in grouped.items()}
    pool_total: dict[uuid.UUID, tuple[Decimal, Decimal]] = {}
    for key, entry in grouped.items():  # a pool limit is for the whole document: add up every line it governs
        row = rows[key]
        if row is not None and row.item_id is None:
            qty, value = pool_total.get(row.pk, (ZERO, ZERO))
            pool_total[row.pk] = (qty + entry["qty"], value + entry["value"])
    out = []
    for key, entry in grouped.items():
        row = rows[key]
        used = selectors.month_used(organization, office, row, exclude_document=document.pk) if row else policy.Used()
        qty, value = pool_total[row.pk] if row is not None and row.item_id is None else (entry["qty"], entry["value"])
        result = policy.check_line(office, entry["item"], entry["pool"], qty, value, used, entry["cost_known"])
        out.append({**entry, **result})
    return out


# ---------------------------------------------------------------- audit and notification helpers
def _record(actor: User | None, action: str, document: StockDocument, organization: Organization, **after: Any) -> None:
    audit.record(
        actor, f"br_store.direct_out.{action}", document, {"after": after} if after else {}, organization=organization
    )


def _info_of(organization: Organization, pk: uuid.UUID, *, lock: bool = False) -> BrIssueInfo:
    query = BrIssueInfo.objects.filter(organization=organization, document_id=pk).select_related(
        "document", "office", "work_type", "employee"
    )
    if lock:
        query = query.select_for_update(of=("self",))
    info = query.first()
    if info is None:
        raise NotFoundError()
    return info


def _requester_id(info: BrIssueInfo) -> str | None:
    return str(info.employee.user_id) if info.employee and info.employee.user_id else None


# ---------------------------------------------------------------- create and change a draft
@transaction.atomic
def create_direct_out(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> StockDocument:
    """A draft stock out for `office` (a store): the receiver, the lines, the work. The stock is held back at once.
    Nothing is made when any line is wrong or the stock is short."""
    document = _draft(actor, organization, office, data)
    _hold(actor, organization, document)
    _record(actor, "created", document, organization, lines=document.lines.count())
    return document


def _draft(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> StockDocument:
    _store(organization, office)
    kind, employee, gang = _receiver(organization, office, data.get("receiver") or {})
    work = _work(organization, kind, data.get("work") or {})
    via = str(data.get("request_via") or RequestVia.PHONE)
    if via not in RequestVia.values:
        raise _invalid("request_via", "Choose phone, in person or app.", "ফোন, সরাসরি বা অ্যাপ বেছে নিন।", "bad_via")
    lines = _read_lines(organization, office, list(data.get("lines") or []))
    party = _receiver_party(actor, organization, office, kind, employee)
    document = drafts.create(
        KIND, actor, organization, _wh(office),
        {"counterparty_id": party.pk, "purpose": work["work_type"].name_en or work["work_type"].code, "remarks": work["work_desc_bn"][:1000]},
        _document_lines(organization, office, lines),
    )  # fmt: skip
    BrIssueInfo.objects.create(
        organization=organization, document=document, office=office, receiver_kind=kind, employee=employee, gang=gang,
        request_via=via, created_by=actor, updated_by=actor, **work,
    )  # fmt: skip
    return document


@transaction.atomic
def update_direct_out(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> StockDocument:
    """Change a draft: any of `receiver`, `work`, `request_via`, `lines` (all lines replaced). The hold is made again."""
    info = _info_of(organization, pk, lock=True)
    if info.stage != IssueStage.DRAFT:
        raise InvalidState()
    office = info.office
    kind, employee, gang = info.receiver_kind, info.employee, info.gang
    if "receiver" in data:
        kind, employee, gang = _receiver(organization, office, data["receiver"])
    work: dict[str, Any] = {}
    if "work" in data:
        work = _work(organization, kind, data["work"])
    elif "receiver" in data and kind == ReceiverKind.OFFICE_USE and not info.work_desc_bn:
        work = {}
    if "request_via" in data:
        if data["request_via"] not in RequestVia.values:
            raise _invalid(
                "request_via", "Choose phone, in person or app.", "ফোন, সরাসরি বা অ্যাপ বেছে নিন।", "bad_via"
            )
        info.request_via = data["request_via"]
    lines = _read_lines(organization, office, list(data["lines"])) if "lines" in data else None
    _release(actor, organization, info.document)  # the new lines are checked against all the free stock
    header: dict[str, Any] = {}
    if "receiver" in data:
        header["counterparty_id"] = _receiver_party(actor, organization, office, kind, employee).pk
    if work:
        header["purpose"] = work["work_type"].name_en or work["work_type"].code
        header["remarks"] = work["work_desc_bn"][:1000]
    document = drafts.update(
        KIND, actor, organization, pk, _version(pk), header,
        _document_lines(organization, office, lines) if lines is not None else None,
    )  # fmt: skip
    info.receiver_kind, info.employee, info.gang, info.updated_by = kind, employee, gang, actor
    for name, value in work.items():
        setattr(info, name, value)
    info.save()
    _hold(actor, organization, document)
    _record(actor, "updated", document, organization)
    return document


# ---------------------------------------------------------------- submit: In-Charge, split, tiers
@transaction.atomic
def submit(actor: User, organization: Organization, pk: uuid.UUID) -> StockDocument:
    """Send the draft on. With In-Charge approval on for direct out (and the actor not the In-Charge) it waits for the
    Store In-Charge; then the over-limit lines go up the tier chain and the rest wait for the OTP."""
    info = _info_of(organization, pk, lock=True)
    if info.stage != IssueStage.DRAFT:
        raise InvalidState()
    document, office = info.document, info.office
    if not document.lines.exists():
        raise _invalid("lines", "The document has no lines.", "ডকুমেন্টে কোনো লাইন নেই।", "no_lines")
    _record(actor, "submitted", document, organization)
    info.updated_by = actor  # who sends it is one of its writers
    info.save(update_fields=["updated_by", "updated_at"])
    instance = rulebook.ask(actor, organization, "direct_out", office, document.pk, written_by=_writers(info))
    if instance is not None:
        _stage(info, actor, IssueStage.WAITING_INCHARGE)
        if instance.status == InstanceStatus.PENDING:
            emit(
                "br.direct_out.submitted", office=office, actor=actor, ref=("br_store.directout", str(document.pk)),
                context={"approver_user_ids": [str(u) for u in instance.waiting_on], "office": office.display_code},
            )  # fmt: skip
        return document
    _after_incharge(actor, organization, info)
    return document


def waits_for_incharge(actor: User, organization: Organization, office: Office) -> bool:
    """Will a document this person sends wait for the Store In-Charge first?"""
    return rulebook.needs_incharge(actor, office, "direct_out")


def _writers(info: BrIssueInfo) -> frozenset[uuid.UUID]:
    document = info.document
    return rulebook.writers(document.created_by_id, document.updated_by_id, info.created_by_id, info.updated_by_id)


def _stage(info: BrIssueInfo, actor: User | None, stage: str, note: str = "") -> None:
    info.stage, info.updated_by = stage, actor
    if note:
        info.note = note[:500]
    info.save()


def _after_incharge(
    actor: User, organization: Organization, info: BrIssueInfo, rules: dict[str, Any] | None = None
) -> None:
    """The Store In-Charge step is over (or was not needed): split the over-limit lines off and route them. `rules`: the
    settings the paper was sent with."""
    document, office = info.document, info.office
    checks = line_checks(organization, office, document)
    over = [c for c in checks if c["status"] == "over"]
    if not over:
        _stage(info, actor, IssueStage.READY)
        _record(actor, "ready", document, organization)
        return
    if len(over) == len(checks):
        _start_tier(actor, organization, info, checks, rules)
        return
    # a mixed document: the over-limit lines move to a child; the parent keeps the lines within their limit
    over_lines = {n for c in over for n in c["line_nos"]}
    moved = list(document.lines.filter(line_no__in=over_lines).order_by("line_no"))
    owner = document.created_by or actor  # the child belongs to who wrote the paper, not to who approved it
    child = drafts.create(
        KIND, owner, organization, _wh(office),
        {"counterparty_id": document.counterparty_id, "purpose": document.purpose, "remarks": document.remarks},
        [
            drafts.DocumentLine(item_id=m.item_id, qty=m.qty, location_id=m.location_id, pool_id=m.pool_id, grade_id=m.grade_id)
            for m in moved
        ],
    )  # fmt: skip
    child_info = BrIssueInfo.objects.create(
        organization=organization, document=child, office=office, receiver_kind=info.receiver_kind, employee=info.employee,
        gang=info.gang, request_via=info.request_via, work_type=info.work_type, line_side=info.line_side, km_from=info.km_from,
        km_to=info.km_to, work_desc_bn=info.work_desc_bn,
        # the material expected back is one figure for the whole work: it stays with the parent
        expects_recovery=False, expected_recovery_qty=None, split_parent=info, created_by=owner, updated_by=owner,
    )  # fmt: skip
    _release(actor, organization, document)
    kept = [
        drafts.DocumentLine(
            item_id=k.item_id, qty=k.qty, location_id=k.location_id, pool_id=k.pool_id, grade_id=k.grade_id
        )
        for k in document.lines.exclude(line_no__in=over_lines).order_by("line_no")
    ]
    drafts.update(
        KIND, actor, organization, document.pk, _version(document.pk), {}, kept
    )  # version and audit stay right
    document.refresh_from_db()
    _hold(actor, organization, document)
    _hold(actor, organization, child)
    _stage(info, actor, IssueStage.READY)
    _record(actor, "split", document, organization, child=str(child.pk), moved=len(moved))
    _record(actor, "ready", document, organization)
    _start_tier(actor, organization, child_info, [c for c in checks if c["status"] == "over"], rules)


def _start_tier(
    actor: User,
    organization: Organization,
    info: BrIssueInfo,
    checks: list[dict[str, Any]],
    rules: dict[str, Any] | None,
) -> None:
    # who approves: the tiers of the limits reached, else the setting `br.chain.over_limit`, else the sub-division
    instance = rulebook.ask(
        actor, organization, "direct_out_over", info.office, info.document_id, written_by=_writers(info),
        over={r for c in checks if c["status"] == "over" for r in c["tier_resolvers"]}, rules=rules, own_scope=False,
    )  # fmt: skip
    assert instance is not None  # a paper over the limit always has a step
    chain = [step["resolver"] for step in instance.steps]
    _stage(info, actor, IssueStage.WAITING_TIER)
    unpriced = sorted({c["item"].code for c in checks if c["reason"] == policy.COST_UNKNOWN})
    _record(
        actor, "over_limit", info.document, organization, chain=chain, **({"cost_unknown": unpriced} if unpriced else {})
    )  # fmt: skip
    if instance.status == InstanceStatus.PENDING:
        emit(
            "br.direct_out.approval_needed", office=info.office, actor=actor, ref=("br_store.directout", str(info.document_id)),
            context={"approver_user_ids": [str(u) for u in instance.waiting_on], "office": info.office.display_code},
        )  # fmt: skip


# ---------------------------------------------------------------- the engine's answers
def _on_incharge_approved(actor: Any, organization: Organization, document_id: uuid.UUID, comment: str) -> None:
    info = _info_of(organization, document_id, lock=True)
    if info.stage == IssueStage.WAITING_INCHARGE:
        _record(actor, "incharge_approved", info.document, organization, comment=comment)
        answered = (
            ApprovalInstance.objects.filter(
                organization=organization, document_type=INCHARGE_TYPE, document_id=document_id
            )
            .order_by("-created_at")
            .first()
        )
        _after_incharge(actor, organization, info, answered.rules if answered else None)


def _on_tier_approved(actor: Any, organization: Organization, document_id: uuid.UUID, comment: str) -> None:
    info = _info_of(organization, document_id, lock=True)
    if info.stage == IssueStage.WAITING_TIER:
        _stage(info, actor, IssueStage.READY)
        _record(actor, "tier_approved", info.document, organization, comment=comment)
        emit(
            "br.direct_out.ready", office=info.office, actor=actor, ref=("br_store.directout", str(document_id)),
            context={"subject_user_id": str(info.document.created_by_id), "office": info.office.display_code},
        )  # fmt: skip


def _on_rejected(actor: Any, organization: Organization, document_id: uuid.UUID, comment: str) -> None:
    info = _info_of(organization, document_id, lock=True)
    if info.stage in (IssueStage.WAITING_INCHARGE, IssueStage.WAITING_TIER):
        _release(actor, organization, info.document)
        drafts.cancel_rejected(KIND, actor, info.document)
        _stage(info, actor, IssueStage.REJECTED, comment)
        _record(actor, "rejected", info.document, organization, comment=comment)
        emit(
            "br.direct_out.rejected", office=info.office, actor=actor, ref=("br_store.directout", str(document_id)),
            context={"subject_user_id": str(info.document.created_by_id), "office": info.office.display_code, "reason": comment},
        )  # fmt: skip


def _on_returned(actor: Any, organization: Organization, document_id: uuid.UUID, comment: str) -> None:
    info = _info_of(organization, document_id, lock=True)
    if info.stage in (IssueStage.WAITING_INCHARGE, IssueStage.WAITING_TIER):
        _stage(info, actor, IssueStage.DRAFT, comment)
        _record(actor, "sent_back", info.document, organization, comment=comment)
        emit(
            "br.direct_out.sent_back", office=info.office, actor=actor, ref=("br_store.directout", str(document_id)),
            context={"subject_user_id": str(info.document.created_by_id), "office": info.office.display_code, "reason": comment},
        )  # fmt: skip


def _load(organization: Organization, document_id: uuid.UUID, *, tier: bool) -> workflow_registry.DocumentInfo | None:
    info = (
        BrIssueInfo.objects.filter(organization=organization, document_id=document_id)
        .select_for_update(of=("self",)).select_related("document", "office").first()
    )  # fmt: skip
    if info is None:
        return None
    ratio = None
    if tier:
        factors = [c["factor"] for c in line_checks(organization, info.office, info.document) if c["status"] == "over"]
        ratio = max(factors) if factors else None
    document = info.document
    return workflow_registry.DocumentInfo(
        number="", title=f"Direct out {info.office.display_code}", version=document.version,
        open_for_approval=document.state == DocumentState.DRAFT, warehouse_id=document.warehouse_id,
        requester_id=document.created_by_id, authors=_writers(info),
        qty_ratio=ratio,
    )  # fmt: skip


def _loader(tier: bool) -> Any:
    def load(organization: Organization, document_id: uuid.UUID) -> workflow_registry.DocumentInfo | None:
        return _load(organization, document_id, tier=tier)

    return load


def register() -> None:
    for code, name_en, name_bn, permission, tier, approved in (
        (
            INCHARGE_TYPE,
            "Direct out: Store In-Charge",
            "সরাসরি ইস্যু: স্টোর ইনচার্জ",
            INCHARGE_APPROVE,
            False,
            _on_incharge_approved,
        ),
        (TIER_TYPE, "Direct out: over the limit", "সরাসরি ইস্যু: সীমা অতিক্রম", TIER_APPROVE, True, _on_tier_approved),
    ):
        workflow_registry.register(
            workflow_registry.DocumentType(
                code=code,
                name_en=name_en,
                name_bn=name_bn,
                approve_permission=permission,
                submit_permission=ISSUE,
                load=_loader(tier),
                on_approved=approved,
                on_rejected=_on_rejected,
                on_returned=_on_returned,
                link=lambda pk: f"/br/approvals?id={pk}",
                announces_outcome=False,
            )
        )


# ---------------------------------------------------------------- OTP and posting
def _otp_roles(info: BrIssueInfo) -> list[str]:
    """Whose code is needed: `issuer`, `receiver` or both, by the setting of this store. A receiver with no person
    (office use) falls back to the issuer. `incharge` is built with the stock-out steps, TODO(CO-228)."""
    mode = str(setting("br.otp.direct_out_recipient", info.office))
    receiver_ok = info.employee is not None
    if mode == "receiver":
        return ["receiver"] if receiver_ok else ["issuer"]
    if mode == "both":
        return ["issuer", "receiver"] if receiver_ok else ["issuer"]
    return ["issuer"]


@transaction.atomic
def request_otp(actor: User, organization: Organization, pk: uuid.UUID, *, ip: str | None = None) -> dict[str, Any]:
    """Send the code(s) that let the issuer post. `{otp_required: False}` when the OTP is switched off."""
    info = _info_of(organization, pk, lock=True)
    if info.stage != IssueStage.READY:
        raise InvalidState()
    if not otp_service.enabled("DIRECT_OUT"):
        return {"otp_required": False}
    service = otp_service.OtpService()
    ref = ("br_store.directout", str(pk))
    sent: dict[str, Any] = {}
    challenges: dict[str, str] = {}
    for role in _otp_roles(info):
        if role == "issuer":
            result = service.send("DIRECT_OUT", user=actor, ref=ref, ip=ip, identity_key=f"direct-out:{pk}:issuer")
        else:
            assert info.employee is not None
            result = service.send(
                "DIRECT_OUT", employee=info.employee, ref=ref, ip=ip, identity_key=f"direct-out:{pk}:receiver"
            )
        challenges[role] = result.challenge_id
        sent[role] = {
            "challenge_id": result.challenge_id,
            "channel": result.channel,
            "masked_target": result.masked_target,
        }
    info.otp_challenges = challenges  # a new code for each person: nobody is verified yet
    info.updated_by = actor
    info.save()
    _record(actor, "otp_sent", info.document, organization, roles=sorted(challenges))
    return {"otp_required": True, "challenges": sent}


def _check_codes(actor: User, organization: Organization, info: BrIssueInfo, codes: dict[str, dict[str, str]]) -> None:
    """Each needed code is right, for this document, and for this person. Not inside a transaction: a wrong code must
    still count as an attempt (the service locks the person after a few in a row). A code that was right stays accepted
    (`verified`), so a wrong second code does not make the first person ask again. Every needed code must be present
    before any is checked: a missing one burns nothing."""
    service = otp_service.OtpService()
    roles = _otp_roles(info)
    done = set(info.otp_challenges.get("verified", []))
    if info.otp_challenges.get("verified_by", {}).get("issuer") != str(actor.pk):
        done.discard("issuer")  # a code verified by another keeper does not stand for this one
    for role in roles:
        asked, given = info.otp_challenges.get(role), codes.get(role) or {}
        if role not in done and (not asked or given.get("challenge_id") != asked or not given.get("code")):
            raise _invalid(
                f"otp.{role}",
                "Ask for the code first, then enter it.",
                "আগে কোড চেয়ে নিন, তারপর লিখুন।",
                "otp_required",
            )
    for role in roles:
        if role in done:
            continue
        result = service.verify(
            info.otp_challenges[role],
            codes[role]["code"],
            user=actor if role == "issuer" else None,
            purpose="DIRECT_OUT",
        )
        if not result.ok:
            raise _invalid(
                f"otp.{role}",
                "The code has expired." if result.reason == "expired" else "The code is wrong.",
                "কোডের মেয়াদ শেষ।" if result.reason == "expired" else "কোডটি ভুল।",
                "otp_expired" if result.reason == "expired" else "otp_invalid",
            )
        done.add(role)
        by = {**info.otp_challenges.get("verified_by", {}), **({"issuer": str(actor.pk)} if role == "issuer" else {})}
        fresh = {**info.otp_challenges, "verified": sorted(done), "verified_by": by}
        BrIssueInfo.objects.filter(pk=info.pk).update(otp_challenges=fresh)
        info.otp_challenges = fresh


def confirm(
    actor: User, organization: Organization, pk: uuid.UUID, codes: dict[str, dict[str, str]] | None = None
) -> StockDocument:
    """Check the code(s), then post. The posting, the challan number and the audit entry are one transaction; two
    confirmations of one document post it once (the second is a 409)."""
    info = _info_of(organization, pk)
    if info.stage == IssueStage.POSTED or info.document.state == DocumentState.POSTED:
        raise InvalidState()
    if info.stage != IssueStage.READY:
        raise InvalidState()
    if otp_service.enabled("DIRECT_OUT"):
        _check_codes(actor, organization, info, codes or {})
    return _post(actor, organization, pk)


@transaction.atomic
def _post(actor: User, organization: Organization, pk: uuid.UUID) -> StockDocument:
    info = _info_of(organization, pk, lock=True)
    if info.stage != IssueStage.READY or info.document.state != DocumentState.DRAFT:
        raise InvalidState()
    document, office = info.document, info.office
    challan = engine_challan(organization, office)
    document.reference_no = challan
    document.remarks = f"চালান {challan}. {document.remarks}"[:1000]
    document.save(update_fields=["reference_no", "remarks"])
    document, _ = drafts.post(KIND, actor, organization, pk, _version(pk), f"br-direct-out-{pk.hex}")
    info.challan_no, info.stage, info.updated_by = challan, IssueStage.POSTED, actor
    info.save()
    _record(actor, "posted", document, organization, challan_no=challan)
    emit(
        "br.direct_out.posted", office=office, actor=actor, ref=("br_store.directout", str(pk)),
        context={"requester_user_id": _requester_id(info), "challan_no": challan, "office": office.display_code},
    )  # fmt: skip
    return document


@transaction.atomic
def issue_of_the_past(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> StockDocument:
    """For the demo seeder only: a direct stock out that is over. The draft is written and posted at once; there is no
    receiver to answer a code, nobody to approve it and nothing to hold the stock back for. The stock, the challan
    number, the ledger and the audit entry are those of any issue. Refused outside demo mode."""
    if not getattr(settings, "BR_DEMO_MODE", False):
        raise PermissionDeniedError()
    document = _draft(actor, organization, office, data)
    BrIssueInfo.objects.filter(document=document).update(stage=IssueStage.READY)
    return _post(actor, organization, document.pk)


def engine_challan(organization: Organization, office: Office) -> str:
    """The next challan number of the series `br.challan` (inside the posting transaction: no gaps, no duplicates)."""
    return settings_services.next_number(
        organization, SERIES, timezone.localdate(), default_prefix="CH", warehouse_id=_wh(office)
    )


# ---------------------------------------------------------------- cancel
@transaction.atomic
def cancel(actor: User, organization: Organization, pk: uuid.UUID) -> StockDocument:
    """Cancel a document that is not posted: its hold is given back and any approval waiting for it is withdrawn. A
    parent takes its child documents with it."""
    info = _info_of(organization, pk, lock=True)
    if info.stage not in OPEN_STAGES:
        raise InvalidState()
    for child in info.children.select_for_update().filter(stage__in=OPEN_STAGES):
        _cancel_one(actor, organization, child)
    _cancel_one(actor, organization, info)
    return info.document


def _cancel_one(actor: User, organization: Organization, info: BrIssueInfo) -> None:
    for kind in (INCHARGE_TYPE, TIER_TYPE):
        engine.withdraw(actor, organization, kind, info.document_id)
    _release(actor, organization, info.document)
    drafts.cancel(KIND, actor, organization, info.document_id, _version(info.document_id))
    _stage(info, actor, IssueStage.CANCELLED)
    _record(actor, "cancelled", info.document, organization)


__all__ = [
    "cancel",
    "confirm",
    "create_direct_out",
    "line_checks",
    "register",
    "request_otp",
    "submit",
    "update_direct_out",
]
_ = (PermissionDeniedError, workflow_selectors, org_selectors, inventory_selectors)
