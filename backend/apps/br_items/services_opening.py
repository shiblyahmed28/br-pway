# ruff: noqa: E501, RUF001
"""br_items: opening stock per SSAE/WAY. One session per office (DRAFT, SUBMITTED, APPROVED, LOCKED). Lines are
item x pool x grade x qty x unit rate. Submitting asks core's approval engine (document type `br.opening`) with a
chain taken from `br.chain.opening`; approving posts ONE core opening document through core's posting service and
locks the session. Nothing here writes balances."""

from __future__ import annotations

import io
import uuid
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation
from itertools import islice
from typing import Any, cast

from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook, load_workbook

from apps.br_comms.notify.services import emit
from apps.br_org import selectors as org_selectors
from apps.br_org.models import Office
from apps.br_store import policy
from apps.inventory import selectors as inventory_selectors
from apps.inventory.models import ItemPool, StockGrade, StockPool
from apps.inventory.services.posting import PostingLine, PostingRequest, post_transaction
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Item
from apps.warehouses.models import Location, SystemLocation
from apps.workflow import registry as workflow_registry
from apps.workflow.models import ApprovalInstance, ApprovalWorkflow, InstanceStatus
from apps.workflow.services import design, engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import ConflictError, NotFoundError, ValidationFailed
from core.common.lengths import parse_ft_in
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from . import selectors
from .models import ItemOfficeSetting, OpeningLine, OpeningSession, OpeningStatus

APPROVAL_TYPE = "br_opening"
ENTER = "br.opening.enter"
APPROVE = "br.opening.approve"
INCHARGE_SETTING = "br.enforce.incharge_opening"
CHAIN_SETTING = "br.chain.opening"
RESOLVERS = ("office_in_charge", "sub_division", "division", "zone")
TEMPLATE_HEAD = ("item code", "item name", "pool", "grade", "qty", "unit", "unit rate")
MAX_ROWS = 20000


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def _locked_error() -> ConflictError:
    return ConflictError(
        "The opening stock is no longer a draft: it cannot be changed.",
        message_bn="প্রারম্ভিক মজুদ আর খসড়া নয়: বদলানো যাবে না।",
        code="session_locked",
    )


# ---------------------------------------------------------------- the session
def session_of(organization: Organization, office: Office) -> OpeningSession | None:
    return OpeningSession.objects.filter(organization=organization, office=office).first()


@transaction.atomic
def start_session(actor: User, organization: Organization, office: Office) -> OpeningSession:
    """The office's session; made empty the first time. Only a store office (one with a warehouse) has opening stock."""
    if office.warehouse_id is None:
        raise _invalid("office", "This office has no store.", "এই অফিসের কোনো স্টোর নেই।", "no_store")
    session, made = OpeningSession.objects.get_or_create(
        organization=organization, office=office, defaults={"created_by": actor, "updated_by": actor}
    )
    if made:
        audit.record(
            actor, "br_items.opening.started", session, {"after": {"office": office.key}}, organization=organization
        )
    return session


def _locked_session(organization: Organization, office: Office) -> OpeningSession:
    session = OpeningSession.objects.select_for_update().filter(organization=organization, office=office).first()
    if session is None:
        raise NotFoundError()
    return session


def _bump(actor: User | None, session: OpeningSession) -> None:
    session.updated_by = actor
    session.save()  # core's VersionedModel raises the version


# ---------------------------------------------------------------- checking lines
def _enabled(organization: Organization, office: Office, item_id: uuid.UUID) -> bool:
    off = ItemOfficeSetting.objects.filter(organization=organization, office=office, item_id=item_id, is_enabled=False)
    return not off.exists()


MAX_QTY = Decimal(10) ** 11  # DECIMAL(14,3)
MAX_RATE = Decimal(10) ** 12  # DECIMAL(14,2)


def _quantity(item: Item, raw: Any, ft_in: set[str]) -> Decimal:
    """A quantity as typed. A unit shown as feet-inches takes `712'-6"` and `712.5`; others take a plain number."""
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
    if not value.is_finite() or value < 0:
        raise ValueError("negative")
    if value >= MAX_QTY:
        raise ValueError("too_big")
    return value.quantize(Decimal("0.001"))


def _rate(raw: Any, *, required: bool) -> Decimal | None:
    if raw is None or str(raw).strip() == "":
        if required:
            raise ValueError("rate_required")
        return None
    try:
        value = Decimal(str(raw).strip().translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")))
    except InvalidOperation:
        raise ValueError("rate") from None
    if not value.is_finite() or value < 0:
        raise ValueError("rate_negative")
    if value >= MAX_RATE:
        raise ValueError("too_big")
    return value.quantize(Decimal("0.01"))


MESSAGES = {
    "no_item": ("Item not found.", "আইটেম পাওয়া যায়নি।"),
    "item_disabled": ("This item is switched off for this office.", "এই অফিসের জন্য আইটেমটি বন্ধ।"),
    "too_big": ("The number is too large.", "সংখ্যাটি অনেক বড়।"),
    "pool": ("Unknown stock category.", "অজানা স্টক ক্যাটাগরি।"),
    "pool_not_allowed": (
        "The item cannot be held in this stock category.",
        "আইটেমটি এই স্টক ক্যাটাগরিতে রাখা যায় না।",
    ),
    "grade": ("Unknown grade.", "অজানা অবস্থা।"),
    "ft_in": ("Not a length: write feet and inches like 712'-6\" or 712.5.", "দৈর্ঘ্য নয়: ৭১২′-৬″ বা ৭১২.৫ লিখুন।"),
    "number": ("Not a number.", "সংখ্যা নয়।"),
    "negative": ("The quantity cannot be negative.", "পরিমাণ ঋণাত্মক হতে পারে না।"),
    "rate": ("The unit rate is not a number.", "একক মূল্য সংখ্যা নয়।"),
    "rate_negative": ("The unit rate cannot be negative.", "একক মূল্য ঋণাত্মক হতে পারে না।"),
    "rate_required": ("A unit rate is required.", "একক মূল্য আবশ্যক।"),
    "unit": ("The unit does not match the item's unit.", "একক আইটেমের এককের সঙ্গে মেলে না।"),
    "duplicate": ("The same item, category and grade appears twice.", "একই আইটেম, ক্যাটাগরি ও অবস্থা দুইবার আছে।"),
}


class Checked:
    """The lookups for a batch of rows: items, pools, grades, allowed pools and the feet-inches units."""

    def __init__(self, organization: Organization, office: Office, *, by_code: bool) -> None:
        self.organization, self.office, self.by_code = organization, office, by_code
        self.pools = {p.code: p for p in StockPool.objects.for_org(organization)}
        self.grades = {g.code: g for g in StockGrade.objects.for_org(organization)}
        self.ft_in: set[str] = set(masterdata_selectors.ft_in_unit_codes(organization))
        self.rate_required = bool(settings_selectors.get("br.opening.rate_required", org=organization))
        self.items: dict[Any, Item] = {}
        self.allowed: dict[uuid.UUID, set[uuid.UUID]] = {}
        self.disabled = set(
            ItemOfficeSetting.objects.filter(organization=organization, office=office, is_enabled=False).values_list(
                "item_id", flat=True
            )
        )

    def load(self, keys: Iterable[Any]) -> None:
        found = Item.objects.filter(organization=self.organization).select_related("base_uom")
        found = found.filter(code__in=list(keys)) if self.by_code else found.filter(pk__in=list(keys))
        self.items = {(i.code if self.by_code else i.pk): i for i in found}
        for item_id, pool_id in ItemPool.objects.filter(
            organization=self.organization, item_id__in=[i.pk for i in self.items.values()]
        ).values_list("item_id", "pool_id"):
            self.allowed.setdefault(item_id, set()).add(pool_id)

    def check(self, row: dict[str, Any]) -> tuple[dict[str, Any] | None, str, str]:
        """(clean line | None, error code, field). A blank quantity means "not entered": no line and no error."""
        item = self.items.get(row.get("item"))
        if item is None:
            return None, "no_item", "item"
        raw_qty = row.get("qty")
        if raw_qty is None or str(raw_qty).strip() == "":
            return None, "", ""
        if item.pk in self.disabled:
            return None, "item_disabled", "item"
        pool, grade = self.pools.get(str(row.get("pool", "")).upper()), self.grades.get(
            str(row.get("grade", "")).upper()
        )
        if pool is None:
            return None, "pool", "pool"
        if grade is None:
            return None, "grade", "grade"
        allowed = self.allowed.get(item.pk)
        if allowed and pool.pk not in allowed:
            return None, "pool_not_allowed", "pool"
        unit = str(row.get("unit") or "").strip()
        if unit and unit.upper() != item.base_uom.code.upper():
            return None, "unit", "unit"
        try:
            qty = _quantity(item, raw_qty, self.ft_in)
        except ValueError as error:
            return None, str(error), "qty"
        try:
            rate = _rate(row.get("unit_rate"), required=self.rate_required and qty > 0)
        except ValueError as error:
            return None, str(error), "unit_rate"
        return {"item": item, "pool": pool, "grade": grade, "qty": qty, "unit_rate": rate}, "", ""


def _error(code: str, field: str, row: int | None = None) -> dict[str, Any]:
    en, bn = MESSAGES[code]
    return {"row": row, "field": field, "code": code, "message": en, "message_bn": bn}


# ---------------------------------------------------------------- saving lines
@transaction.atomic
def save_lines(actor: User, organization: Organization, office: Office, rows: list[dict[str, Any]]) -> dict[str, int]:
    """Upsert the lines typed on the screen: `{item, pool, grade, qty, unit_rate}` (ids and codes). A blank or zero
    quantity removes the line. Nothing is saved when any row is wrong. Only a draft can change (409)."""
    if len(rows) > MAX_ROWS:
        raise _invalid("rows", "Too many rows in one request.", "একসঙ্গে অনেক বেশি সারি।", "too_many")
    session = start_session(actor, organization, office)
    session = _locked_session(organization, office)
    if session.status != OpeningStatus.DRAFT:
        raise _locked_error()
    checked = Checked(organization, office, by_code=False)
    checked.load({uuid.UUID(str(r["item"])) for r in rows if r.get("item")})
    clean: list[tuple[int, dict[str, Any] | None]] = []
    errors: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    for number, row in enumerate(rows, start=1):
        row = {**row, "item": uuid.UUID(str(row["item"])) if row.get("item") else None}
        line, code, field = checked.check(row)
        if code:
            errors.append(_error(code, field, number))
            continue
        key = (row["item"], str(row.get("pool")).upper(), str(row.get("grade")).upper())
        if key in seen:
            errors.append(_error("duplicate", "item", number))
        seen.add(key)
        clean.append((number, line))
    if errors:
        raise ValidationFailed(
            f"{len(errors)} rows are wrong.", message_bn=f"{len(errors)}টি সারি ভুল।",
            details=[{"field": f"rows[{e['row']}].{e['field']}", "code": e["code"], "message": e["message"]} for e in errors],
        )  # fmt: skip
    saved = removed = 0
    changes: list[dict[str, Any]] = []  # per-line before/after for the audit entry (draft lines are replaced in place)
    for number, line in clean:
        row = rows[number - 1]
        pool = checked.pools.get(str(row.get("pool", "")).upper())
        grade = checked.grades.get(str(row.get("grade", "")).upper())
        if pool is None or grade is None:  # a blank quantity on a row that names no real pool or grade: nothing to do
            continue
        item_id = uuid.UUID(str(row["item"]))
        existing = OpeningLine.objects.filter(session=session, item_id=item_id, pool=pool, grade=grade)
        existing_one = existing.first()
        was = None if existing_one is None else {"qty": str(existing_one.qty), "rate": str(existing_one.unit_rate)}
        named = f"{item_id}|{pool.code}|{grade.code}"
        if line is None or line["qty"] == 0:
            removed += existing.delete()[0]
            if was:
                changes.append({"line": named, "before": was, "after": None})
            continue
        changes.append(
            {"line": named, "before": was, "after": {"qty": str(line["qty"]), "rate": str(line["unit_rate"])}}
        )
        if existing_one is None:
            OpeningLine.objects.create(
                organization=organization, session=session, item=line["item"], pool=pool, grade=grade,
                qty=line["qty"], unit_rate=line["unit_rate"], created_by=actor, updated_by=actor,
            )  # fmt: skip
        else:
            existing_one.qty, existing_one.unit_rate, existing_one.updated_by = line["qty"], line["unit_rate"], actor
            existing_one.save()
        saved += 1
    _bump(actor, session)
    audit.record(
        actor, "br_items.opening.lines_saved", session, {"before": {"lines": [c["before"] for c in changes]},
                                                   "after": {"saved": saved, "removed": removed, "changes": changes}},
        organization=organization,
    )  # fmt: skip
    return {"saved": saved, "removed": removed}


# ---------------------------------------------------------------- the approval chain
def chain_for(organization: Organization, office: Office, *, by_incharge: bool = False) -> list[str]:
    """The chain of `br.chain.opening` for this office: the store's In-Charge switch (its own override, else the
    default) puts `office_in_charge` first or takes it out (BR rule 4; policy in `br_store.policy`)."""
    return [c for c in policy.chain_for("opening", office, by_incharge=by_incharge) if c in RESOLVERS]


def _ensure_workflow(actor: User, organization: Organization, office: Office, chain: list[str]) -> ApprovalWorkflow:
    """The engine's workflow of this office: made the first time, its steps replaced when the chain changed (core's
    `design.ensure_workflow`: audited, and idempotent)."""
    return design.ensure_workflow(
        actor,
        organization,
        document_type=APPROVAL_TYPE,
        name_en=f"BR opening stock: {office.key}",
        name_bn=f"প্রারম্ভিক মজুদ: {office.key}",
        warehouse_id=cast(Any, office.warehouse_id),  # a store always has one
        steps=[{"resolver": code} for code in chain],
        source="br_items.opening",
    )


@transaction.atomic
def submit(actor: User, organization: Organization, office: Office) -> OpeningSession:
    """Ask for approval of the draft. A session with no lines cannot be submitted; the chain must name approvers."""
    session = _locked_session(organization, office)
    if session.status != OpeningStatus.DRAFT:
        raise _locked_error()
    if not session.lines.exists():
        raise _invalid("lines", "Enter at least one quantity first.", "আগে অন্তত একটি পরিমাণ লিখুন।", "no_lines")
    own = org_selectors.office_qs(actor, organization, policy.INCHARGE_APPROVE).filter(pk=office.pk).exists()
    chain = chain_for(organization, office, by_incharge=own)
    if not chain:
        raise _invalid("chain", "The approval chain is empty.", "অনুমোদনের ধারা ফাঁকা।", "no_chain")
    _ensure_workflow(actor, organization, office, chain)
    session.status, session.submitted_by, session.submitted_at, session.send_back_note = (
        OpeningStatus.SUBMITTED, actor, timezone.now(), "",
    )  # fmt: skip
    _bump(actor, session)
    instance = engine.submit(actor, organization, APPROVAL_TYPE, session.pk)
    audit.record(
        actor, "br_items.opening.submitted", session, {"after": {"chain": chain, "incharge_step_skipped": own}}, organization=organization
    )  # fmt: skip
    if instance.status == InstanceStatus.PENDING:
        emit(
            "br.opening.submitted", office=office, actor=actor, ref=("br_items.openingsession", str(session.pk)),
            context={"approver_user_ids": [str(u) for u in instance.waiting_on], "office": office.display_code},
        )  # fmt: skip
    session.refresh_from_db()
    return session


def current_approval(organization: Organization, session: OpeningSession) -> ApprovalInstance | None:
    from apps.workflow import selectors as workflow_selectors

    return workflow_selectors.pending(organization, APPROVAL_TYPE, session.pk)


@transaction.atomic
def approve(actor: User, organization: Organization, office: Office) -> OpeningSession:
    """One approver's yes. The last yes calls `approved`, which posts and locks."""
    session = session_of(organization, office)
    instance = current_approval(organization, session) if session else None
    if session is None or instance is None:
        raise NotFoundError()
    engine.act(actor, organization, instance.pk, "APPROVE")
    session.refresh_from_db()
    return session


@transaction.atomic
def send_back(actor: User, organization: Organization, office: Office, comment: str) -> OpeningSession:
    """An approver returns the draft to the store with a reason."""
    session = session_of(organization, office)
    instance = current_approval(organization, session) if session else None
    if session is None or instance is None:
        raise NotFoundError()
    if not comment.strip():
        raise _invalid("comment", "Say why it is sent back.", "কেন ফেরত পাঠানো হচ্ছে তা লিখুন।", "required")
    engine.act(actor, organization, instance.pk, "RETURN", comment)
    session.refresh_from_db()
    return session


# ---------------------------------------------------------------- what the engine calls
def _load(organization: Organization, pk: uuid.UUID) -> workflow_registry.DocumentInfo | None:
    session = (
        OpeningSession.objects.for_org(organization).select_for_update().filter(pk=pk).select_related("office").first()
    )
    if session is None or session.office.warehouse_id is None:
        return None
    authors = frozenset(x for x in (session.created_by_id, session.submitted_by_id) if x)
    return workflow_registry.DocumentInfo(
        number=f"OPN-{session.office.display_code}", title=f"Opening stock {session.office.display_code}",
        version=session.version, open_for_approval=session.status == OpeningStatus.SUBMITTED,
        warehouse_id=session.office.warehouse_id, requester_id=session.submitted_by_id, authors=authors,
    )  # fmt: skip


def approved(actor: User, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    """The last approver said yes: post one core opening document for the office, then lock."""
    session = OpeningSession.objects.select_for_update().select_related("office").get(organization=organization, pk=pk)
    if session.status != OpeningStatus.SUBMITTED:
        return
    session.status, session.approved_by, session.approved_at = OpeningStatus.APPROVED, actor, timezone.now()
    _bump(actor, session)
    post(actor, organization, session)


def post(actor: User, organization: Organization, session: OpeningSession) -> None:
    office = session.office
    assert office.warehouse_id is not None
    places = Location.objects.filter(warehouse_id=office.warehouse_id, is_active=True)
    wanted = str(settings_selectors.get("br.opening.location", org=organization) or "").strip()
    location = (places.filter(full_code=wanted).first() if wanted else None) or (
        # the receiving place, where every BR receipt goes: requisitions and issues take stock from there
        places.filter(system_type=SystemLocation.RECEIVING).first()
        or places.order_by("created_at").first()
    )
    if location is None:
        raise _invalid("office", "The store has no location to post to.", "স্টোরে পোস্ট করার স্থান নেই।", "no_location")
    status = next(s for s in inventory_selectors.statuses(organization) if s.code == "AVAILABLE")
    lines = [
        PostingLine(
            item_id=line.item_id, qty=line.qty, uom_id=line.item.base_uom_id, to_location_id=location.pk,
            to_status_id=status.pk, pool_id=line.pool_id, grade_id=line.grade_id, unit_cost=line.unit_rate,
        )
        for line in session.lines.select_related("item")
    ]  # fmt: skip
    result = post_transaction(
        PostingRequest(
            organization=organization, txn_type="OPENING", lines=tuple(lines), warehouse_id=office.warehouse_id,
            remarks=f"Opening stock {office.key}", source_doc_type="br_items.openingsession", source_doc_id=session.pk,
        ),
        actor,
        f"br-opening-{session.pk.hex}",
    )  # fmt: skip
    session.status, session.locked_at, session.core_document_id = (
        OpeningStatus.LOCKED, timezone.now(), result.transaction.pk,
    )  # fmt: skip
    _bump(actor, session)
    audit.record(
        actor, "br_items.opening.locked", session, {"after": {"transaction": str(result.transaction.pk)}},
        organization=organization,
    )  # fmt: skip
    emit("br.opening.locked", office=office, actor=actor, ref=("br_items.openingsession", str(session.pk)),
         context={"office": office.display_code})  # fmt: skip


def _back_to_draft(actor: User, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    session = OpeningSession.objects.select_for_update().get(organization=organization, pk=pk)
    if session.status == OpeningStatus.SUBMITTED:
        session.status, session.send_back_note = OpeningStatus.DRAFT, comment[:500]
        _bump(actor, session)
        audit.record(
            actor, "br_items.opening.sent_back", session, {"after": {"note": comment}}, organization=organization
        )


def owner(organization: Organization, pk: uuid.UUID) -> Any:
    """For attachments: the papers of an opening stock follow the store's warehouse scope (core files)."""
    from core.files.owners import OwnerRecord

    session = OpeningSession.objects.filter(organization=organization, pk=pk).select_related("office").first()
    if session is None:
        return None
    return OwnerRecord(session, session.office.org_unit_id, session.office.warehouse_id)


def _is_open(organization: Organization, pk: uuid.UUID) -> bool:
    """For attachments (UPSTREAM-007): papers can no longer be added once the opening stock is locked."""
    return not OpeningSession.objects.filter(organization=organization, pk=pk, status=OpeningStatus.LOCKED).exists()


def register() -> None:
    from core.files import owners

    owners.register("br_items.openingsession", owner, view_permission=None, is_open=_is_open)
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=APPROVAL_TYPE,
            name_en="Opening stock",
            name_bn="প্রারম্ভিক মজুদ",
            approve_permission=APPROVE,
            submit_permission=ENTER,
            load=_load,
            on_approved=approved,
            on_rejected=_back_to_draft,
            on_returned=_back_to_draft,
            link=lambda pk: "/br/opening",
            announces_outcome=False,
        )
    )


# ---------------------------------------------------------------- Excel
def _cell_text(value: str) -> str:
    """A name written into a cell must not start a formula."""
    return "'" + value if value[:1] in ("=", "+", "-", "@") else value


def template_xlsx(organization: Organization, office: Office) -> bytes:
    """Every enabled item x allowed pool x grade, quantities blank; for the store to fill and upload."""
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.title = "opening"
    sheet.append(list(TEMPLATE_HEAD))
    current = {
        (line.item_id, line.pool_id, line.grade_id): line
        for line in OpeningLine.objects.filter(organization=organization, session__office=office)
    }
    pools = list(StockPool.objects.for_org(organization).filter(is_default=False).order_by("code"))
    grades = list(StockGrade.objects.for_org(organization).filter(is_default=False).order_by("code"))
    for item, allowed in selectors.opening_items(organization, office):
        for pool in pools:
            if allowed and pool.pk not in allowed:
                continue
            for grade in grades:
                line = current.get((item.pk, pool.pk, grade.pk))
                sheet.append(
                    [item.code, _cell_text(item.name_bn or item.name_en), pool.code, grade.code,
                     line.qty if line else None, item.base_uom.code,
                     line.unit_rate if line and line.unit_rate is not None else None]
                )  # fmt: skip
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def import_xlsx(
    actor: User, organization: Organization, office: Office, content: bytes, *, save: bool = True
) -> dict[str, Any]:
    """Check every row of the uploaded template. Nothing is saved when any row is wrong; the report names each one.
    A locked session answers 409 also for a check only."""
    existing = session_of(organization, office)
    if existing is not None and existing.status != OpeningStatus.DRAFT:
        raise _locked_error()
    try:
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        sheet = book.active
        assert sheet is not None
        table = list(islice(sheet.iter_rows(values_only=True), MAX_ROWS + 2))
    except Exception:
        raise _invalid(
            "file", "This is not an Excel (.xlsx) file.", "এটি Excel (.xlsx) ফাইল নয়।", "bad_file"
        ) from None
    if not table or [str(c or "").strip().lower() for c in table[0][:7]] != list(TEMPLATE_HEAD):
        raise _invalid(
            "file", "The columns are not those of the template.", "কলামগুলো টেমপ্লেটের মতো নয়।", "bad_columns"
        )
    body = [(n, r) for n, r in enumerate(table[1:], start=2) if any(c not in (None, "") for c in r)]
    if len(body) > MAX_ROWS or len(table) > MAX_ROWS + 1:
        raise _invalid("file", "Too many rows.", "অনেক বেশি সারি।", "too_many")
    checked = Checked(organization, office, by_code=True)
    checked.load({str(r[0]).strip() for _, r in body if r[0]})
    errors: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    filled = 0
    for number, r in body:
        cells = list(r) + [None] * (7 - len(r))
        row = {"item": str(cells[0]).strip() if cells[0] else None, "pool": cells[2], "grade": cells[3],
               "qty": cells[4], "unit": cells[5], "unit_rate": cells[6]}  # fmt: skip
        line, code, field = checked.check(row)
        if code:
            errors.append(_error(code, field, number))
            continue
        key = (str(row["item"]), str(row["pool"]).upper(), str(row["grade"]).upper())
        if key in seen:
            errors.append(_error("duplicate", "item", number))
            continue
        seen.add(key)
        item = checked.items[row["item"]]
        if line is None:  # blank: removes the line of that row, if there is one
            rows.append({"item": item.pk, "pool": str(row["pool"]), "grade": str(row["grade"]), "qty": None})
            continue
        filled += 1
        rows.append({"item": item.pk, "pool": line["pool"].code, "grade": line["grade"].code,
                     "qty": str(line["qty"]), "unit_rate": None if line["unit_rate"] is None else str(line["unit_rate"])})  # fmt: skip
    report: dict[str, Any] = {"rows": len(body), "filled": filled, "errors": errors, "saved": False}
    if not errors and save and filled + len(rows) > 0:
        save_lines(actor, organization, office, rows)
        report["saved"] = True
    return report


def is_approved(office: Office) -> bool:
    """The opening stock of the store is approved and posted: one of the checks before it goes live."""
    return OpeningSession.objects.filter(office=office, status=OpeningStatus.LOCKED).exists()
