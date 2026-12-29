# ruff: noqa: E501
"""br_transfer: a transfer arrives. Inspection first where it is on for the store (off by default), then each item is
counted. What is right is usable at once, without an approval. What is short or damaged stays "on the way" until the
AEN/SAEN of the receiving store approves the difference, which then leaves the books."""

from __future__ import annotations

import uuid
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.br_comms.notify.services import emit
from apps.br_org import holders
from apps.br_org import services as org_services
from apps.br_org.models import Employee
from apps.br_store import rulebook
from apps.br_store import services_req as store_requisitions
from apps.br_store.services_out import _invalid, _quantity, _uuid
from apps.inventory.models import StockTransferEvent
from apps.inventory.services import transfers as core
from apps.masterdata import selectors as masterdata_selectors
from apps.workflow import registry as workflow_registry
from apps.workflow.models import ApprovalInstance, InstanceStatus
from core.accounts.models import User
from core.common.exceptions import InvalidState, PermissionDeniedError, UnprocessableError
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from . import services_send
from .models import (
    InspectionResult,
    InspectionStatus,
    TransferInspection,
    TransferOrderInfo,
    TransferOrderLine,
    TransferStage,
)
from .services import (
    APPROVER_POSTS_SETTING,
    DAMAGE_APPROVE,
    DISPATCH_PERM,
    DISPATCH_TYPE,
    INCHARGE_APPROVE,
    INSPECT_APPROVE_PERM,
    INSPECT_PERM,
    RECEIVE_PERM,
    REPORT_OWNER,
    SHORTAGE_TYPE,
    ZERO,
    _in_reach,
    _info,
    _record,
    _words,
    lines_of,
)


def _amount(line: TransferOrderLine, raw: Any, ft_in: set[str], field: str) -> Decimal:
    """A counted quantity; nothing at all is an answer too."""
    try:
        if Decimal(str(raw).strip()) == 0:
            return ZERO
    except InvalidOperation:
        pass
    try:
        return _quantity(line.item, raw, ft_in)
    except ValueError:
        raise _invalid(field, "Enter the quantity.", "পরিমাণ লিখুন।", "qty") from None


def _rows(info: TransferOrderInfo, raw: Any) -> list[tuple[int, TransferOrderLine, dict[str, Any]]]:
    """The lines of the order, each with what the caller says about it. Every item is answered, none is guessed."""
    said = {_uuid(x.get("line")): x for x in raw if isinstance(x, dict)} if isinstance(raw, list) else {}
    lines = lines_of(info)
    if set(said) - {x.pk for x in lines}:
        raise _invalid("lines", "This line is not in the transfer.", "লাইনটি এই স্থানান্তরে নেই।", "line")
    for n, line in enumerate(lines, start=1):
        if line.pk not in said:
            raise _invalid(f"lines[{n}]", "Count every item.", "প্রতিটি আইটেম গুনে লিখুন।", "required")
    return [(n, line, said[line.pk]) for n, line in enumerate(lines, start=1)]


# ---------------------------------------------------------------- inspection
@transaction.atomic
def assign_team(actor: User, organization: Organization, pk: uuid.UUID, employee_ids: list[Any]) -> TransferInspection:
    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.destination, INSPECT_PERM)
    if not info.inspection_required or info.stage != TransferStage.IN_TRANSIT:
        raise InvalidState(
            "This transfer is not waiting for an inspection.", message_bn="এই স্থানান্তরে পরিদর্শনের অপেক্ষা নেই।"
        )
    ids = {_uuid(x) for x in employee_ids or []}
    team = list(
        Employee.objects.filter(
            organization=organization, pk__in=ids, is_active=True, office__in=(info.source, info.destination)
        )
    )
    if not team or len(team) != len(ids):
        raise _invalid("team", "Choose the inspection team.", "পরিদর্শন দল বেছে নিন।", "required")
    inspection = TransferInspection.objects.create(
        organization=organization, order=info, team=[e.pk for e in team], created_by=actor, updated_by=actor
    )
    info.stage, info.updated_by = TransferStage.INSPECTION, actor
    info.save()
    _record(actor, "inspection_team", info, organization, team=len(team))
    return inspection


def _inspection(info: TransferOrderInfo) -> TransferInspection:
    found = TransferInspection.objects.select_for_update().filter(order=info).first()
    if found is None or info.stage != TransferStage.INSPECTION:
        raise InvalidState("This transfer is not being inspected.", message_bn="এই স্থানান্তরের পরিদর্শন চলছে না।")
    return found


@transaction.atomic
def submit_report(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> TransferInspection:
    """`{result, report, lines?: [{line, accepted_qty}]}`: the lines only when a part was accepted."""
    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.destination, INSPECT_PERM)
    inspection = _inspection(info)
    if inspection.status != InspectionStatus.ASSIGNED:
        raise InvalidState()
    result, text = str(data.get("result", "")), str(data.get("report", "")).strip()
    if result not in InspectionResult.values:
        raise _invalid(
            "result",
            "Choose accepted, partly accepted or rejected.",
            "গৃহীত, আংশিক বা প্রত্যাখ্যাত বেছে নিন।",
            "result",
        )
    if not text:
        raise _invalid("report", "Write the report.", "প্রতিবেদন লিখুন।", "required")
    if result == InspectionResult.PARTIAL:
        ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
        lines = []
        for n, line, row in _rows(info, data.get("lines")):
            field = f"lines[{n}].accepted_qty"
            line.accepted_qty = _amount(line, row.get("accepted_qty"), ft_in, field)
            if line.accepted_qty > line.qty:
                raise _invalid(field, "More than was sent.", "পাঠানোর চেয়ে বেশি।", "qty")
            lines.append(line)
        if all(x.accepted_qty == x.qty for x in lines):
            raise _invalid("lines", "Partly accepted is less than was sent.", "আংশিক গ্রহণ পাঠানোর চেয়ে কম।", "qty")
    else:
        lines = lines_of(info)
        for line in lines:
            line.accepted_qty = ZERO if result == InspectionResult.REJECTED else line.qty
    for line in lines:
        line.updated_by = actor
        line.save()
    inspection.result, inspection.report_bn = result, text
    inspection.status, inspection.updated_by, inspection.reported_by = InspectionStatus.SUBMITTED, actor, actor
    inspection.save()
    _record(actor, "inspection_reported", info, organization, result=result,
            accepted=[str(x.accepted_qty) for x in lines])  # fmt: skip
    # the report is approved on the page of the transfer, not in the inbox
    emit("br.transfer.report_submitted", office=info.destination, actor=actor, ref=("br_transfer.order", str(info.pk)),
         context={"approver_user_ids": [str(u) for u in report_approvers(organization, info) if u != actor.pk],
                  **_words(info), "office": info.destination.display_code, "link": f"/br/transfer/{info.pk}"})  # fmt: skip
    return inspection


def _approver_posts(organization: Organization) -> set[str]:
    raw = str(settings_selectors.get(APPROVER_POSTS_SETTING, org=organization))
    return {x.strip().upper() for x in raw.split(",") if x.strip()}


def holds_approver_post(actor: User, organization: Organization) -> bool:
    posts = _approver_posts(organization)
    return any(p.post.upper() in posts for p in holders.posts_now(actor, organization))


def report_approvers(organization: Organization, info: TransferOrderInfo) -> list[uuid.UUID]:
    """The holders of the approver posts in the nearest office above the receiving store that has any."""
    office = info.destination.parent
    while office is not None:
        if found := holders.holder_ids(office, _approver_posts(organization)):
            return found
        office = office.parent
    return []


@transaction.atomic
def approve_report(actor: User, organization: Organization, pk: uuid.UUID) -> TransferInspection:
    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.destination, INSPECT_APPROVE_PERM)
    if not holds_approver_post(actor, organization):
        raise PermissionDeniedError()  # master settings say which posts approve a report
    inspection = _inspection(info)
    if inspection.status != InspectionStatus.SUBMITTED:
        raise InvalidState()
    if inspection.reported_by_id == actor.pk:  # the writer never approves their own report
        raise PermissionDeniedError()
    inspection.status, inspection.approved_by, inspection.updated_by = InspectionStatus.APPROVED, actor, actor
    inspection.save()
    _record(actor, "inspection_approved", info, organization)
    return inspection


# ---------------------------------------------------------------- receive
class _Load:
    """What is still on the way of each line, place by place: core keeps one line per place it was taken from."""

    def __init__(self, info: TransferOrderInfo) -> None:
        from apps.inventory import selectors as inventory_selectors

        totals = inventory_selectors.transfer_totals(info.transfer)
        self.left: dict[Any, list[list[Any]]] = {}
        for x in info.transfer.lines.order_by("line_no"):
            row = [x.pk, inventory_selectors.outstanding(totals.get(x.pk))]
            self.left.setdefault((x.item_id, x.pool_id, x.grade_id), []).append(row)

    def take(self, line: TransferOrderLine, qty: Decimal) -> list[core.Part]:
        parts = []
        for row in self.left.get((line.item_id, line.pool_id, line.grade_id), []):
            got = min(row[1], qty)
            if got > 0:
                parts.append(core.Part(row[0], got))
                row[1] -= got
                qty -= got
        if qty > 0:
            raise InvalidState()  # cannot happen: the counted quantity was checked against what was sent
        return parts


def _key(info: TransferOrderInfo, what: str) -> str:
    """A transfer may be received in several goes (a recount): each posting has its own key."""
    return f"br-transfer-{what}-{info.pk.hex}-{StockTransferEvent.objects.filter(transfer_id=info.transfer_id).count()}"


@transaction.atomic
def receive(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> TransferOrderInfo:
    """`{lines: [{line, qty_good, qty_damaged?, reason?}]}`, one for every item. What is right is stock at once. What is
    short (sent less good less damaged) or damaged needs a reason and waits for the AEN/SAEN of the receiving store.
    With inspection on, the approved report comes first; what it refused goes back to the sending store."""
    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.destination, RECEIVE_PERM)
    if info.stage not in (TransferStage.IN_TRANSIT, TransferStage.INSPECTION):
        raise InvalidState()
    if services_send.closes_by_paper(info):
        raise UnprocessableError(
            "This store is not live yet. The sending store closes the transfer with the signed challan.",
            message_bn="এই স্টোর এখনো চালু হয়নি। প্রেরক স্টোর স্বাক্ষরিত চালান দিয়ে স্থানান্তরটি শেষ করবে।",
            code="store_not_live",
        )
    if info.inspection_required:
        inspection = TransferInspection.objects.filter(order=info).first()
        if inspection is None or inspection.status != InspectionStatus.APPROVED:
            raise UnprocessableError("The inspection report is not approved yet.", message_bn="পরিদর্শন প্রতিবেদন এখনও অনুমোদিত নয়।", code="inspection_pending",
                                     details=[{"field": "stage", "code": "inspection_pending", "message": "Inspection pending"}])  # fmt: skip
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    load = _Load(info)
    good: list[core.Part] = []
    back: list[core.Part] = []
    lines: list[TransferOrderLine] = []
    for n, line, row in _rows(info, data.get("lines")):
        cap = line.qty if line.accepted_qty is None or not info.inspection_required else line.accepted_qty
        line.qty_received = _amount(line, row.get("qty_good"), ft_in, f"lines[{n}].qty_good")
        line.qty_damaged = _amount(line, row.get("qty_damaged") or "0", ft_in, f"lines[{n}].qty_damaged")
        if line.qty_received + line.qty_damaged > cap:
            said = f"{line.item.code}: at most {cap.normalize():f} can be received."
            raise UnprocessableError(said, message_bn=f"{line.item.code}: সর্বোচ্চ {services_send._bn(f'{cap.normalize():f}')} গ্রহণ করা যায়।", code="over_received",
                                     details=[{"field": f"lines[{n}].qty_good", "code": "over_received", "message": said}])  # fmt: skip
        line.qty_short = cap - line.qty_received - line.qty_damaged
        line.qty_returned = line.qty - cap  # refused at the inspection: not a shortage
        line.reason = str(row.get("reason") or "").strip()[:300]
        if line.qty_short + line.qty_damaged > 0 and not line.reason:
            raise _invalid(f"lines[{n}].reason", "Say why some of it is short or damaged.", "কেন কম বা ক্ষতিগ্রস্ত তা লিখুন।", "required")  # fmt: skip
        good += load.take(line, line.qty_received)
        back += load.take(line, line.qty_returned)
        lines.append(line)
    system = org_services.system_actor()
    if good:
        core.receive(system, organization, info.transfer_id, good, _key(info, "receive"))
    if back:  # core returns it to where it left from
        core.resolve_discrepancy(
            system, organization, info.transfer_id, core.RETURN, back, _key(info, "return"),
            reason_code="", remarks=f"পরিদর্শনে প্রত্যাখ্যাত {info.challan_no}",
        )  # fmt: skip
        _record(actor, "returned_to_source", info, organization, qty=[str(x.qty_returned) for x in lines])
    for line in lines:
        line.updated_by = actor
        line.save()
    missing = any(x.qty_short + x.qty_damaged > 0 for x in lines)
    info.received_at, info.updated_by = timezone.now(), actor
    info.stage = (
        TransferStage.SHORTAGE if missing else TransferStage.RECEIVED if good or not back else TransferStage.RETURNED
    )
    info.save()
    _record(
        actor, "received", info, organization,
        lines=[{"item": x.item.code, "good": str(x.qty_received), "short": str(x.qty_short), "damaged": str(x.qty_damaged)} for x in lines],
    )  # fmt: skip
    asked = info.request.created_by_id if info.request else None
    emit("br.transfer.received", office=info.destination, actor=actor, ref=("br_transfer.order", str(info.pk)),
         context={"extra_office_ids": [str(info.source_id)], **_words(info, lines), "office": info.destination.display_code,
                  "requester_user_id": str(asked) if asked else None, "subject_user_id": str(info.ordered_by_id)})  # fmt: skip
    if good and info.request:
        store_requisitions.tell_stock_arrived(organization, info.destination, info.request.requisition_ref, actor)
    if missing:
        _propose(actor, organization, info)
    return info


# ---------------------------------------------------------------- the difference
def may_recount(info: TransferOrderInfo) -> bool:
    """The difference was sent back: nobody is asked about it now."""
    return (
        info.stage == TransferStage.SHORTAGE
        and not ApprovalInstance.objects.filter(
            organization=info.organization,
            document_id=info.pk,
            document_type=SHORTAGE_TYPE,
            status=InstanceStatus.PENDING,
        ).exists()
    )


@transaction.atomic
def recount(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> TransferOrderInfo:
    """`{reason, lines?: [{line, qty_found}]}`. The AEN/SAEN sent the difference back: the store says again why, and
    receives what it has found meanwhile. With nothing missing any more the transfer is closed without an approval."""
    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.destination, RECEIVE_PERM)
    if not may_recount(info):
        raise InvalidState()
    reason = str(data.get("reason") or "").strip()[:300]
    if not reason:
        raise _invalid("reason", "Give the reason again.", "কারণ আবার লিখুন।", "required")
    found: list[core.Part] = []
    missing = False
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    load = _Load(info)
    said = {_uuid(x.get("line")): x.get("qty_found") for x in data.get("lines") or [] if isinstance(x, dict)}
    for n, line in enumerate(lines_of(info), start=1):
        out = line.qty_short + line.qty_damaged
        qty = _amount(line, said.get(line.pk) or "0", ft_in, f"lines[{n}].qty_found")
        if qty > out:
            raise _invalid(f"lines[{n}].qty_found", "More than was missing.", "যা কম ছিল তার চেয়ে বেশি।", "qty")
        if qty > 0:
            found += load.take(line, qty)
            line.qty_received = (line.qty_received or ZERO) + qty
            short = min(line.qty_short, qty)
            line.qty_short -= short
            line.qty_damaged -= qty - short
        if out > 0:
            line.reason, line.updated_by = reason, actor
            line.save()
        missing = missing or line.qty_short + line.qty_damaged > 0
    if found:
        core.receive(org_services.system_actor(), organization, info.transfer_id, found, _key(info, "recount"))
    info.note, info.updated_by = "", actor
    if not missing:
        info.stage = TransferStage.RECEIVED
    info.save()
    _record(actor, "difference_again", info, organization, reason=reason, missing=missing)
    if missing:
        _propose(actor, organization, info)
    return info


def _propose(actor: User, organization: Organization, info: TransferOrderInfo) -> None:
    instance = rulebook.ask(
        actor, organization, "transfer_shortage", info.destination, info.pk, written_by=rulebook.writers(actor.pk), own_scope=False
    )  # fmt: skip
    assert instance is not None  # a difference always has a step
    missing = [x for x in lines_of(info) if x.qty_short + x.qty_damaged > 0]
    words = {**_words(info, missing), "qty": f"{(missing[0].qty_short + missing[0].qty_damaged).normalize():f}"}
    _record(actor, "difference_proposed", info, organization, items=len(missing))
    emit("br.transfer.shortage", office=info.destination, actor=actor, ref=("br_transfer.order", str(info.pk)),
         context={"extra_office_ids": [str(info.source_id)], **words, "office": info.destination.display_code, "subject_user_id": str(info.ordered_by_id),
                  "approver_user_ids": [str(u) for u in instance.waiting_on] if instance.status == InstanceStatus.PENDING else []})  # fmt: skip


def _difference_approved(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    """The write-off is posted in core as the BR system actor (D-BR-037); the approver is named in BR's own audit."""
    info = _info(organization, pk, lock=True)
    if info.stage != TransferStage.SHORTAGE:
        return
    why = "; ".join(dict.fromkeys(x.reason for x in lines_of(info) if x.reason))
    core.resolve_discrepancy(
        org_services.system_actor(), organization, info.transfer_id, core.WRITE_OFF, [], f"br-transfer-writeoff-{info.pk.hex}",
        reason_code="", remarks=f"ঘাটতি {info.challan_no}: {why}"[:500],
    )  # fmt: skip
    info.stage, info.updated_by = TransferStage.CLOSED, actor
    info.save()
    _record(actor, "difference_written_off", info, organization, approver=str(actor.pk),
            lines=[{"item": x.item.code, "short": str(x.qty_short), "damaged": str(x.qty_damaged)} for x in lines_of(info)])  # fmt: skip


def _difference_refused(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    info = _info(organization, pk, lock=True)
    if info.stage == TransferStage.SHORTAGE:
        info.note, info.updated_by = comment[:500], actor
        info.save()
        _record(actor, "difference_refused", info, organization, comment=comment)


# ---------------------------------------------------------------- papers sent before 13.6
def _dispatch_approved(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    info = _info(organization, pk, lock=True)
    if info.stage == TransferStage.WAITING_DISPATCH:
        services_send._send(actor, organization, info)


def _dispatch_closed(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    """Not released: the transfer is ordered again, the In-Charge's words kept."""
    info = _info(organization, pk, lock=True)
    if info.stage == TransferStage.WAITING_DISPATCH:
        info.stage, info.note, info.updated_by = TransferStage.ORDERED, comment[:500], actor
        info.save()
        _record(actor, "dispatch_refused", info, organization, comment=comment)


# ---------------------------------------------------------------- wiring
def _load_for(open_stage: str, title: str, *, at_destination: bool) -> Any:
    def load(organization: Organization, pk: uuid.UUID) -> workflow_registry.DocumentInfo | None:
        info = (
            TransferOrderInfo.objects.filter(organization=organization, pk=pk)
            .select_for_update(of=("self",))
            .select_related("transfer", "source", "destination")
            .first()
        )
        if info is None:
            return None
        decides = info.destination if at_destination else info.source
        return workflow_registry.DocumentInfo(
            number=info.challan_no, title=f"{title} {info.source.display_code}→{info.destination.display_code}",
            version=info.transfer.version, open_for_approval=info.stage == open_stage,
            warehouse_id=decides.warehouse_id,  # type: ignore[arg-type]
            requester_id=info.updated_by_id,
            authors=frozenset({info.updated_by_id} if info.updated_by_id else ()),
        )  # fmt: skip

    return load


def _report_owner(organization: Organization, pk: uuid.UUID) -> Any:
    """Files of an inspection report hang off the order; whoever reaches the receiving store may read them."""
    from core.files.owners import OwnerRecord

    info = TransferOrderInfo.objects.filter(organization=organization, pk=pk).select_related("destination").first()
    return OwnerRecord(info, info.destination.org_unit_id, info.destination.warehouse_id) if info else None


def _report_is_open(organization: Organization, pk: uuid.UUID) -> bool:
    """Files are added while the report is being written, never after it was sent."""
    return TransferInspection.objects.filter(
        order__organization=organization, order_id=pk, status=InspectionStatus.ASSIGNED
    ).exists()


def _paper_owner(organization: Organization, pk: uuid.UUID) -> Any:
    """The signed challan hangs off the order; the sending store adds it and reads it."""
    from core.files.owners import OwnerRecord

    info = TransferOrderInfo.objects.filter(organization=organization, pk=pk).select_related("source").first()
    return OwnerRecord(info, info.source.org_unit_id, info.source.warehouse_id) if info else None


def _paper_is_open(organization: Organization, pk: uuid.UUID) -> bool:
    info = TransferOrderInfo.objects.filter(organization=organization, pk=pk).select_related("destination").first()
    return info is not None and services_send.closes_by_paper(info)


def register() -> None:
    from core.files import owners

    owners.register(
        REPORT_OWNER, _report_owner, view_permission=None, manage_permission=INSPECT_PERM, is_open=_report_is_open
    )
    owners.register(
        services_send.PAPER_OWNER, _paper_owner, view_permission=None, manage_permission=DISPATCH_PERM, is_open=_paper_is_open
    )  # fmt: skip
    workflow_registry.register(
        workflow_registry.DocumentType(  # no new ones: the code of the SSAE took its place (13.6)
            code=DISPATCH_TYPE, name_en="Transfer dispatch: Store In-Charge", name_bn="স্থানান্তর প্রেরণ: স্টোর ইনচার্জ",
            approve_permission=INCHARGE_APPROVE, submit_permission=DISPATCH_PERM,
            load=_load_for(TransferStage.WAITING_DISPATCH, "Dispatch", at_destination=False),
            on_approved=_dispatch_approved, on_rejected=_dispatch_closed, on_returned=_dispatch_closed,
            link=lambda pk: f"/br/transfer/{pk}", announces_outcome=False,
        )
    )  # fmt: skip
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=SHORTAGE_TYPE, name_en="Transfer: short or damaged", name_bn="স্থানান্তরে ঘাটতি বা ক্ষতি",
            approve_permission=DAMAGE_APPROVE, submit_permission=RECEIVE_PERM,
            load=_load_for(TransferStage.SHORTAGE, "Difference", at_destination=True),
            on_approved=_difference_approved, on_rejected=_difference_refused, on_returned=_difference_refused,
            link=lambda pk: f"/br/transfer/{pk}", announces_outcome=False,
        )
    )  # fmt: skip
