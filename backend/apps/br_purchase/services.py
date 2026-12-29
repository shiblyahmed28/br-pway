# ruff: noqa: E501
"""br_purchase: purchase requisition (docs/modules/br_purchase.md).

Draft -> submit (chain `br.chain.pr`, plus `zone` above the CE threshold) -> approved, awaiting supply -> stock in against
it (the 4.4 hook updates `qty_received`) -> closed when every line is received. The DEN can close or cancel it with a
reason. Approvers may reduce a quantity; the approved quantity is the ceiling for receipts. The Store In-Charge writes it
(docs/WORKFLOW.md). A line without a rate has no value, so the CE is asked as well (13.8)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.br_comms.notify.services import emit
from apps.br_org import selectors as org_selectors
from apps.br_org.models import Office
from apps.br_store import hooks, rulebook
from apps.br_store.models import BrReceiptInfo
from apps.br_store.services_out import _invalid, _quantity, _uuid
from apps.inventory.models import ItemPool, StockPool
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Item, Tracking
from apps.workflow import registry as workflow_registry
from apps.workflow.models import ApprovalInstance, InstanceStatus
from apps.workflow.services import engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import InvalidState, NotFoundError
from core.organizations.models import Organization
from core.settings_registry import services as settings_services

from .models import OPEN_FOR_SUPPLY, PrLine, PrStatus, PurchaseRequisition, ReceiptLink

CREATE, APPROVE, VIEW, CLOSE = "br.pr.create", "br.pr.approve", "br.pr.view", "br.pr.close"
TYPE = "br_pr"
SERIES = "br.pr"
ZERO = Decimal(0)


def _record(actor: User | None, action: str, pr: PurchaseRequisition, organization: Organization, **after: Any) -> None:
    audit.record(actor, f"br_purchase.{action}", pr, {"after": after} if after else {}, organization=organization)


def _store(organization: Organization, office: Office | None) -> Office:
    if office is None or office.warehouse_id is None or office.organization_id != organization.pk:
        raise NotFoundError()
    return office


# ---------------------------------------------------------------- read helpers
def visible(actor: User, organization: Organization, pk: uuid.UUID, *, lock: bool = False) -> PurchaseRequisition:
    query = PurchaseRequisition.objects.filter(
        organization=organization, pk=pk, office__in=org_selectors.office_qs(actor, organization, VIEW)
    )
    if lock:
        query = query.select_for_update(of=("self",))
    found = query.select_related("office").first()
    if found is None:
        raise NotFoundError()
    return found


def _own(actor: User, organization: Organization, pk: uuid.UUID, perm: str) -> PurchaseRequisition:
    """The PR, locked, when its office is in the caller's reach for `perm`."""
    found = (
        PurchaseRequisition.objects.select_for_update(of=("self",))
        .filter(organization=organization, pk=pk, office__in=org_selectors.office_qs(actor, organization, perm))
        .select_related("office")
        .first()
    )
    if found is None:
        raise NotFoundError()
    return found


# ---------------------------------------------------------------- draft
def _allowed(organization: Organization, items: Any) -> dict[Any, list[StockPool]]:
    """The categories each item may be held in. An item with no list may be held in every one."""
    found: dict[Any, list[StockPool]] = {}
    for held in ItemPool.objects.filter(organization=organization, item_id__in=list(items)).select_related("pool"):
        found.setdefault(held.item_id, []).append(held.pool)
    return found


def _held_there(item: Item, pool: StockPool, allowed: dict[Any, list[StockPool]], n: int) -> None:
    """Said before the approvals: after them the delivered items could not be received (audit 10.2)."""
    may = allowed.get(item.pk)
    if may and pool not in may:
        raise _invalid(
            f"lines[{n}].pool",
            f"{item.name_en or item.name_bn} cannot be held in {pool.name_en}. Choose: "
            + ", ".join(p.name_en for p in may) + ".",
            f"{item.name_bn} {pool.name_bn}-এ রাখা যায় না। বেছে নিন: " + ", ".join(p.name_bn for p in may) + "।",
            "pool_not_allowed",
        )  # fmt: skip


def _lines(organization: Organization, rows: Any) -> list[dict[str, Any]]:
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise _invalid("lines", "A requisition has 1 to 100 lines.", "লাইন সংখ্যা ১ থেকে ১০০।", "out_of_range")
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    pools = {p.code: p for p in StockPool.objects.for_org(organization).filter(is_active=True)}
    items = {
        i.pk: i
        for i in Item.objects.filter(
            organization=organization, pk__in={_uuid(r.get("item")) for r in rows if isinstance(r, dict)}
        ).select_related("base_uom")
    }
    allowed = _allowed(organization, items)
    out, seen = [], set()
    for n, row in enumerate(rows, start=1):
        row = row if isinstance(row, dict) else {}
        item, pool = items.get(_uuid(row.get("item"))), pools.get(str(row.get("pool", "")).upper())
        field = ""
        if item is None or item.tracking_mode != Tracking.BULK:
            field = "item"
        elif pool is None:
            field = "pool"
        else:
            _held_there(item, pool, allowed, n)
        if not field:
            assert item is not None and pool is not None
            try:
                qty = _quantity(item, row.get("qty"), ft_in)
            except ValueError:
                field, qty = "qty", ZERO
            rate = row.get("est_rate")
            try:
                est = None if rate in (None, "") else Decimal(str(rate)).quantize(Decimal("0.01"))
                if est is not None and (not est.is_finite() or est < 0):
                    raise InvalidOperation
                est = est or None  # nothing costs nothing: 0 says that the rate is not known
            except InvalidOperation:
                field, est = "est_rate", None
            if (item.pk, pool.pk) in seen:
                field = "item"
            seen.add((item.pk, pool.pk))
        if field:
            raise _invalid(f"lines[{n}].{field}", "This line is not valid.", "লাইনটি সঠিক নয়।", field)
        out.append({"item": item, "pool": pool, "qty": qty, "est_rate": est})
    return out


def _write_lines(actor: User, organization: Organization, pr: PurchaseRequisition, rows: list[dict[str, Any]]) -> None:
    pr.lines.all().delete()
    PrLine.objects.bulk_create(
        [
            PrLine(
                organization=organization,
                pr=pr,
                line_no=n,
                item=x["item"],
                pool=x["pool"],
                qty=x["qty"],
                est_rate=x["est_rate"],
                created_by=actor,
                updated_by=actor,
            )
            for n, x in enumerate(rows, start=1)
        ]
    )
    pr.est_total = sum(((x["est_rate"] or ZERO) * x["qty"] for x in rows), ZERO).quantize(Decimal("0.01"))


def value_of(lines: Iterable[PrLine]) -> Decimal | None:
    """What the requisition is worth, or None while a rate is missing."""
    worth = ZERO
    for line in lines:
        qty = line.qty if line.approved_qty is None else line.approved_qty
        if line.est_rate is None and qty > 0:
            return None
        worth += qty * (line.est_rate or ZERO)
    return worth


def _justification(data: dict[str, Any]) -> str:
    text = str(data.get("justification", "")).strip()
    if not text:
        raise _invalid("justification", "Say why it is needed.", "কেন প্রয়োজন তা লিখুন।", "required")
    return text[:500]


@transaction.atomic
def create(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> PurchaseRequisition:
    _store(organization, office)
    text, rows = _justification(data), _lines(organization, data.get("lines"))
    number = settings_services.next_number(
        organization, SERIES, timezone.localdate(), default_prefix="PR", warehouse_id=office.warehouse_id
    )
    pr = PurchaseRequisition.objects.create(
        organization=organization, no=number, office=office, justification=text, created_by=actor, updated_by=actor
    )
    _write_lines(actor, organization, pr, rows)
    pr.save()
    _record(actor, "created", pr, organization, no=number)
    return pr


@transaction.atomic
def update(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> PurchaseRequisition:
    pr = _own(actor, organization, pk, CREATE)
    if pr.status != PrStatus.DRAFT:
        raise InvalidState()
    if "justification" in data:
        pr.justification = _justification(data)
    if "lines" in data:
        _write_lines(actor, organization, pr, _lines(organization, data["lines"]))
    pr.updated_by = actor
    pr.save()
    _record(actor, "updated", pr, organization)
    return pr


@transaction.atomic
def cancel_draft(actor: User, organization: Organization, pk: uuid.UUID) -> PurchaseRequisition:
    pr = _own(actor, organization, pk, CREATE)
    if pr.status != PrStatus.DRAFT:
        raise InvalidState()
    pr.status, pr.closed_at, pr.updated_by = PrStatus.CANCELLED, timezone.now(), actor
    pr.save()
    _record(actor, "cancelled", pr, organization)
    return pr


# ---------------------------------------------------------------- submit and approve
@transaction.atomic
def submit(actor: User, organization: Organization, pk: uuid.UUID) -> PurchaseRequisition:
    pr = _own(actor, organization, pk, CREATE)
    if pr.status != PrStatus.DRAFT or not pr.lines.exists():
        raise InvalidState()
    lines = list(pr.lines.select_related("item", "pool"))
    allowed = _allowed(organization, {x.item_id for x in lines})
    for n, line in enumerate(lines, start=1):  # an old draft, or the item's categories changed since
        _held_there(line.item, line.pool, allowed, n)
    pr.status, pr.note, pr.updated_by = PrStatus.IN_APPROVAL, "", actor
    pr.save()
    worth = value_of(lines)
    instance = rulebook.ask(
        actor, organization, "purchase", pr.office, pr.pk, written_by=_writers(pr), value=worth, unpriced=worth is None
    )
    assert instance is not None  # a purchase requisition always has a step
    _record(actor, "submitted", pr, organization, est_total=str(pr.est_total))
    if instance.status == InstanceStatus.PENDING:
        emit("br.pr.submitted", office=pr.office, actor=actor, ref=("br_purchase.pr", str(pr.pk)),
             context={"approver_user_ids": [str(u) for u in instance.waiting_on], "office": pr.office.display_code, "no": pr.no})  # fmt: skip
    return pr


def _instance(organization: Organization, pk: uuid.UUID) -> ApprovalInstance:
    found = ApprovalInstance.objects.filter(
        organization=organization, document_type=TYPE, document_id=pk, status=InstanceStatus.PENDING
    ).first()
    if found is None:
        raise InvalidState()
    return found


def _is_zero(raw: Any) -> bool:
    try:
        return Decimal(str(raw).strip()) == 0
    except InvalidOperation:
        return False


def _reduce(organization: Organization, pr: PurchaseRequisition, quantities: dict[str, Any] | None) -> None:
    """An approver's smaller quantity per line number (never above what was asked; 0 drops the line)."""
    if not quantities:
        return
    lines = {x.line_no: x for x in pr.lines.select_related("item__base_uom")}
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    for key, raw in quantities.items():
        line = lines.get(int(key)) if str(key).isdigit() else None
        if line is None:
            raise _invalid("quantities", "Unknown line.", "অজানা লাইন।", "not_found")
        if not str(raw).strip():  # a blank box means "leave as asked"
            continue
        try:
            qty = ZERO if _is_zero(raw) else _quantity(line.item, raw, ft_in)
        except ValueError:
            raise _invalid(f"quantities.{key}", "The quantity is not valid.", "পরিমাণ সঠিক নয়।", "number") from None
        ceiling = line.qty if line.approved_qty is None else line.approved_qty  # a later approver cannot undo a cut
        if qty > ceiling:
            raise _invalid(f"quantities.{key}", "More than was asked.", "চাওয়ার চেয়ে বেশি।", "over_asked")
        line.approved_qty = qty
        line.save(update_fields=["approved_qty", "updated_at"])


@transaction.atomic
def approve(
    actor: User, organization: Organization, pk: uuid.UUID, quantities: dict[str, Any] | None = None, comment: str = ""
) -> PurchaseRequisition:
    """The caller's yes, with smaller quantities if wanted. After the last step the PR waits for supply."""
    pr = visible(actor, organization, pk, lock=True)
    if pr.status != PrStatus.IN_APPROVAL:
        raise InvalidState()
    instance = _instance(organization, pk)
    _reduce(organization, pr, quantities)
    engine.act(actor, organization, instance.pk, "APPROVE", comment)
    return PurchaseRequisition.objects.get(pk=pk)


@transaction.atomic
def answer(actor: User, organization: Organization, pk: uuid.UUID, action: str, comment: str) -> PurchaseRequisition:
    """`RETURN` (back to the writer, comment required) or `REJECT`."""
    pr = visible(actor, organization, pk, lock=True)
    if pr.status != PrStatus.IN_APPROVAL:
        raise InvalidState()
    if not comment.strip():
        raise _invalid("comment", "Say why.", "কারণ লিখুন।", "required")
    engine.act(actor, organization, _instance(organization, pk).pk, action, comment)
    return PurchaseRequisition.objects.get(pk=pk)


def _load(organization: Organization, pk: uuid.UUID) -> workflow_registry.DocumentInfo | None:
    pr = (
        PurchaseRequisition.objects.filter(organization=organization, pk=pk)
        .select_for_update(of=("self",))
        .select_related("office")
        .first()
    )
    if pr is None:
        return None
    return workflow_registry.DocumentInfo(
        number=pr.no, title=f"PR {pr.no} {pr.office.display_code}", version=1, open_for_approval=pr.status == PrStatus.IN_APPROVAL,
        warehouse_id=pr.office.warehouse_id, requester_id=pr.created_by_id,  # type: ignore[arg-type]
        authors=_writers(pr),
    )  # fmt: skip


def _writers(pr: PurchaseRequisition) -> frozenset[uuid.UUID]:
    return rulebook.writers(pr.created_by_id, pr.updated_by_id)


def _on_approved(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    pr = PurchaseRequisition.objects.select_for_update().select_related("office").get(pk=pk)
    for line in pr.lines.all():
        if line.approved_qty is None:
            line.approved_qty = line.qty
            line.save(update_fields=["approved_qty", "updated_at"])
    lines = list(pr.lines.all())
    pr.est_total = sum(((x.approved_qty or ZERO) * (x.est_rate or ZERO) for x in lines), ZERO)  # on what was approved
    nothing = all((x.approved_qty or ZERO) == 0 for x in lines)
    pr.status, pr.updated_by = (PrStatus.CANCELLED if nothing else PrStatus.APPROVED_AWAITING_SUPPLY), actor
    if nothing:
        pr.closed_reason, pr.closed_at = "Nothing was approved.", timezone.now()
    pr.save()
    _record(actor, "approved", pr, organization)
    emit("br.pr.approved", office=pr.office, actor=actor, ref=("br_purchase.pr", str(pr.pk)),
         context={"requester_user_id": str(pr.created_by_id) if pr.created_by_id else None, "office": pr.office.display_code, "no": pr.no})  # fmt: skip


def _on_rejected(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    pr = PurchaseRequisition.objects.select_for_update().get(pk=pk)
    pr.status, pr.note, pr.closed_at, pr.updated_by = PrStatus.REJECTED, comment[:500], timezone.now(), actor
    pr.save()
    _record(actor, "rejected", pr, organization, comment=comment)


def _on_returned(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    pr = PurchaseRequisition.objects.select_for_update().get(pk=pk)
    pr.lines.update(approved_qty=None)
    pr.status, pr.note, pr.updated_by = PrStatus.DRAFT, comment[:500], actor
    pr.save()
    _record(actor, "sent_back", pr, organization, comment=comment)


# ---------------------------------------------------------------- supply
def _different_pool(rows: dict[tuple[Any, Any], Any], item_id: Any, pool_id: Any) -> Any:
    """D-BR-051: the PR line of this item in another pool, when the keeper received it as another category."""
    same_item = [line for (i, p), line in rows.items() if i == item_id and p != pool_id]
    return same_item[0] if len(same_item) == 1 else None


def check_receipt(office: Office, pr_no: str, lines: list[Any], reason: str = "") -> None:
    """Refuse a stock-in against a PR that is not open for supply, or lines that are not on it or over the ceiling.
    A line received in another category than the PR line is accepted when the keeper gives a reason (D-BR-051)."""
    pr = PurchaseRequisition.objects.filter(
        organization=office.organization, office=office, no=pr_no, status__in=OPEN_FOR_SUPPLY
    ).first()
    if pr is None:
        raise _invalid(
            "header.pr_ref",
            "This purchase requisition is not open for supply.",
            "এই ক্রয় চাহিদা সরবরাহের জন্য খোলা নেই।",
            "pr_not_open",
        )
    open_lines = {(x.item_id, x.pool_id): x for x in pr.lines.all()}
    asked: dict[tuple[Any, Any], Decimal] = {}
    for n, line in enumerate(lines, start=1):
        key = (line.item.pk, line.pool.pk)
        found = open_lines.get(key)
        if found is None and (other := _different_pool(open_lines, line.item.pk, line.pool.pk)) is not None:
            if not reason.strip():
                raise _invalid(
                    f"lines[{n}].pool",
                    "This category differs from the purchase requisition. Give a reason.",
                    "ক্যাটাগরি ক্রয় চাহিদার থেকে আলাদা। কারণ লিখুন।",
                    "pool_differs",
                )
            found, key = other, (other.item_id, other.pool_id)
        if found is None:
            raise _invalid(
                f"lines[{n}].item",
                "This item is not on the purchase requisition.",
                "আইটেমটি ক্রয় চাহিদায় নেই।",
                "not_on_pr",
            )
        asked[key] = asked.get(key, ZERO) + line.qty
        if asked[key] > (found.approved_qty or ZERO) - found.qty_received:
            raise _invalid(
                f"lines[{n}].qty", "More than is still approved.", "অনুমোদিত অবশিষ্টের চেয়ে বেশি।", "over_approved"
            )


def on_receipt(info: BrReceiptInfo, rows: list[dict[str, Any]]) -> None:
    """Inside the posting of an AGAINST_PR receipt: add what came to the lines, close lines and the PR when full."""
    pr = (
        PurchaseRequisition.objects.select_for_update()
        .filter(organization=info.organization, office=info.office, no=info.pr_ref)
        .first()
    )
    if pr is None:
        return
    if pr.status not in OPEN_FOR_SUPPLY:  # stopped or closed after the draft was written
        raise _invalid(
            "header.pr_ref",
            "This purchase requisition is not open for supply.",
            "এই ক্রয় চাহিদা সরবরাহের জন্য খোলা নেই।",
            "pr_not_open",
        )
    for row in rows:
        line = PrLine.objects.select_for_update().filter(pr=pr, item_id=row["item"], pool__code=row["pool"]).first()
        if line is None and (info.note or "").strip():  # received in another category, with the reason (D-BR-051)
            line = PrLine.objects.select_for_update().filter(pr=pr, item_id=row["item"]).first()
        if line is None:  # the draft check should have refused it; never post stock that no PR line covers
            raise _invalid(
                "lines.item",
                "This item is not on the purchase requisition.",
                "এই পণ্য ক্রয় চাহিদায় নেই।",
                "not_on_pr",
            )
        if line.qty_received + Decimal(row["qty"]) > (line.approved_qty or ZERO):  # another receipt got there first
            raise _invalid(
                "lines.qty", "More than is still approved.", "অনুমোদিত অবশিষ্টের চেয়ে বেশি।", "over_approved"
            )
        line.qty_received += Decimal(row["qty"])
        line.save(update_fields=["qty_received", "updated_at"])
        link, _ = ReceiptLink.objects.get_or_create(
            organization=info.organization,
            pr_line=line,
            receipt=info,
            defaults={"qty": Decimal(row["qty"]), "created_by": info.updated_by, "updated_by": info.updated_by},
        )
        if not _:
            link.qty += Decimal(row["qty"])
            link.save(update_fields=["qty", "updated_at"])
    _settle(pr, info.updated_by)
    emit("br.pr.received", office=pr.office, actor=info.updated_by, ref=("br_purchase.pr", str(pr.pk)),
         context={"requester_user_id": str(pr.created_by_id) if pr.created_by_id else None, "office": pr.office.display_code, "no": pr.no})  # fmt: skip


def on_receipt_undone(info: BrReceiptInfo, actor: User | None) -> None:
    """Inside the reversal of an AGAINST_PR receipt: what it brought is still to come. A requisition that was full is
    open for supply again; one the DEN stopped stays stopped."""
    links = list(ReceiptLink.objects.select_for_update().filter(organization=info.organization, receipt=info))
    if not links:
        return
    pr = PurchaseRequisition.objects.select_for_update().get(lines=links[0].pr_line_id)
    for link in links:
        line = PrLine.objects.select_for_update().get(pk=link.pr_line_id)
        line.qty_received -= link.qty
        line.save(update_fields=["qty_received", "updated_at"])
        link.delete()
    if pr.closed_reason or pr.status not in (PrStatus.CLOSED, PrStatus.PARTLY_RECEIVED):
        return
    left = any(x.qty_received > 0 for x in pr.lines.all())
    pr.status, pr.updated_by = PrStatus.PARTLY_RECEIVED if left else PrStatus.APPROVED_AWAITING_SUPPLY, actor
    pr.closed_at = None
    pr.save()
    _record(actor, "receipt_reversed", pr, pr.organization, receipt=info.document.number)


def line_done(line: PrLine) -> bool:
    return line.qty_received >= (line.approved_qty or ZERO)


def _settle(pr: PurchaseRequisition, actor: User | None) -> None:
    lines = list(pr.lines.all())
    full = all(line_done(x) for x in lines)
    status = PrStatus.CLOSED if full else PrStatus.PARTLY_RECEIVED
    if pr.status != status:
        pr.status, pr.updated_by = status, actor
        pr.closed_at = timezone.now() if full else None
        pr.save()
        _record(actor, "closed" if full else "partly_received", pr, pr.organization)


@transaction.atomic
def close(actor: User, organization: Organization, pk: uuid.UUID, reason: str) -> PurchaseRequisition:
    """The DEN stops a PR that is waiting for supply: nothing received yet means cancelled, otherwise closed."""
    pr = _own(actor, organization, pk, CLOSE)
    if pr.status not in OPEN_FOR_SUPPLY:
        raise InvalidState()
    if not reason.strip():
        raise _invalid("reason", "Say why.", "কারণ লিখুন।", "required")
    got = any(x.qty_received > 0 for x in pr.lines.all())
    pr.status = PrStatus.CLOSED if got else PrStatus.CANCELLED
    pr.closed_reason, pr.closed_at, pr.updated_by = reason.strip()[:300], timezone.now(), actor
    pr.save()
    _record(actor, "stopped", pr, organization, status=pr.status, reason=reason)
    return pr


def register() -> None:
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=TYPE, name_en="Purchase requisition", name_bn="ক্রয় চাহিদা", approve_permission=APPROVE, submit_permission=CREATE,
            load=_load, on_approved=_on_approved, on_rejected=_on_rejected, on_returned=_on_returned,
            link=lambda pk: f"/br/pr/{pk}", announces_outcome=False,
        )
    )  # fmt: skip
    hooks.register_receipt_hook(on_receipt)
    hooks.register_receipt_check(check_receipt)
    hooks.register_undone_hook(on_receipt_undone)
