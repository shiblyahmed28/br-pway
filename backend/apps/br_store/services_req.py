# ruff: noqa: E501
"""br_store: requisitions from the office or the mobile app, partial issue, collection with a code, and the return of
unused items (4.5).

The requisition itself is core's (`apps.workflow`): its lines, its approval through the engine, the hold on stock, the
issue and the handover. BR adds `BrReqInfo` (who asked from where, for what work, who collects), a challan number and a
"ready" mark per issue (`BrReqIssue`), the code on collection (OTP purpose REQ_COLLECT) and `BrReturn`.

BR users hold core's requisition permissions (create, approve, issue) through their role templates. Approval: the
store's In-Charge; "forward up" hands the approval to the sub-division approver with the engine's delegation."""

from __future__ import annotations

import uuid
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from typing import Any

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.br_comms.notify.services import emit
from apps.br_items.models import ItemOfficeSetting
from apps.br_org import approvals as org_approvals
from apps.br_org import holders
from apps.br_org import selectors as org_selectors
from apps.br_org.models import Employee, Gang, Office
from apps.inventory import selectors as inventory_selectors
from apps.inventory.models import StockGrade, TransactionLine
from apps.inventory.services.documents import drafts, returns
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata import services as masterdata_services
from apps.masterdata.models import Item, Tracking
from apps.workflow import registry as workflow_registry
from apps.workflow.models import ApprovalInstance, InstanceStatus, Requisition, RequisitionLine, RequisitionState
from apps.workflow.services import engine, fulfilment, requisitions
from core.accounts.models import User
from core.audit import services as audit
from core.common.digits import bangla_digits
from core.common.exceptions import (
    InvalidState,
    NotFoundError,
    PermissionDeniedError,
    UnprocessableError,
    ValidationFailed,
)
from core.organizations.models import Organization
from core.rbac.selectors import has_permission

from . import rulebook, selectors, services_code, services_limits
from .models import (
    BrIssueInfo,
    BrReqInfo,
    BrReqIssue,
    BrReturn,
    BrReturnRequest,
    IssueStage,
    ReqVia,
    ReturnRequestState,
    WorkType,
)
from .services_out import _invalid, _quantity, _uuid, _work, engine_challan, item_words

RECEIVE = "br.store.receive"
APPROVE = "workflow.requisition.approve"
ISSUE = "workflow.requisition.issue"
RETURN_KIND = replace(returns.KIND, permission=RECEIVE, source_doc_type="br.return")
ZERO = Decimal(0)


# ---------------------------------------------------------------- helpers
def _record(
    actor: User | None, action: str, requisition: Requisition, organization: Organization, **after: Any
) -> None:
    audit.record(
        actor, f"br_store.req.{action}", requisition, {"after": after} if after else {}, organization=organization
    )


def _info(organization: Organization, pk: uuid.UUID, *, lock: bool = False) -> BrReqInfo:
    query = BrReqInfo.objects.filter(organization=organization, requisition_id=pk).select_related(
        "requisition", "office", "gang", "work_type", "collector", "requester_employee"
    )
    if lock:
        query = query.select_for_update(of=("self",))
    info = query.first()
    if info is None:
        raise NotFoundError()
    return info


def visible(actor: User, organization: Organization, pk: uuid.UUID) -> BrReqInfo:
    """The requisition, when core's scope shows it to the actor (own, to approve, the store's); else 404."""
    from . import selectors_req

    if not selectors_req.requisitions(actor, organization).filter(requisition=pk).exists():
        raise NotFoundError()
    return _info(organization, pk)


def _requester_id(info: BrReqInfo, code: str = "") -> str:
    """Who hears about it: the person the requisition is for, when they have a login, else the one who wrote it. Sent
    back goes to the writer, who has to change it."""
    person = info.requester_employee
    if code != "br.req.sent_back" and person is not None and person.user_id:
        return str(person.user_id)
    return str(info.requisition.requester_id)


def _tell(code: str, info: BrReqInfo, actor: User | None, **context: Any) -> None:
    emit(code, office=info.office, actor=actor, ref=("workflow.requisition", info.requisition.number),
         context={"link": f"/br/requisitions?id={info.requisition_id}", "requester_user_id": _requester_id(info, code), "office": info.office.display_code, **context})  # fmt: skip


def tell_stock_arrived(organization: Organization, office: Office, number: str, actor: User) -> None:
    """A transfer that was asked for this requisition reached the store: the person who asked hears of it, also when
    the rest was handed out meanwhile (the wording promises nothing). The number comes with the transfer request, so it
    finds only a requisition of the same store."""
    info = (
        BrReqInfo.objects.filter(requisition__organization=organization, office=office, requisition__number=number)
        .exclude(requisition__state__in=(RequisitionState.REJECTED, RequisitionState.CANCELLED))
        .select_related("requisition", "office", "requester_employee")
        .first()
        if number
        else None
    )
    if info is not None:
        _tell("br.req.stock_arrived", info, actor)


def _version(pk: uuid.UUID) -> str:
    return str(Requisition.objects.values_list("version", flat=True).get(pk=pk))


def _ft_in(organization: Organization) -> set[str]:
    return set(masterdata_selectors.ft_in_unit_codes(organization))


def _asked(organization: Organization, office: Office, rows: list[dict[str, Any]]) -> list[requisitions.AskedLine]:
    if not rows or len(rows) > 100:
        raise _invalid("lines", "A requisition has 1 to 100 lines.", "লাইন সংখ্যা ১ থেকে ১০০।", "out_of_range")
    items = {
        i.pk: i
        for i in Item.objects.filter(
            organization=organization, pk__in={_uuid(r.get("item")) for r in rows if r.get("item")}
        ).select_related("base_uom")
    }
    ft = _ft_in(organization)
    off = set(ItemOfficeSetting.objects.filter(office=office, is_enabled=False).values_list("item_id", flat=True))
    out = []
    for number, row in enumerate(rows, start=1):
        item = items.get(_uuid(row.get("item")))
        if item is None or not item.is_active or item.tracking_mode != Tracking.BULK or item.pk in off:
            raise _invalid(f"lines[{number}].item", "Choose an item.", "একটি আইটেম বাছুন।", "no_item")
        try:
            qty = _quantity(item, row.get("qty"), ft)
        except ValueError as error:
            raise _invalid(
                f"lines[{number}].qty", "The quantity is not valid.", "পরিমাণ সঠিক নয়।", str(error)
            ) from None
        out.append(requisitions.AskedLine(item.pk, qty, None, str(row.get("purpose", ""))[:300]))
    return out


def _header(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> dict[str, Any]:
    """Without the right to write for others a person names only themselves, and a gang and collector of the store."""
    for_others = has_permission(actor, organization, "br.req.raise_for")
    via = str(data.get("via") or ReqVia.APP)
    if via not in ReqVia.values:
        raise _invalid("via", "Choose app or office.", "অ্যাপ বা অফিস বাছুন।", "invalid_choice")
    work = data.get("work") or {}
    parsed = _work(organization, "REQ", work) if work.get("work_type") else None
    gang = (
        Gang.objects.filter(organization=organization, pk=_uuid(data.get("gang"))).first() if data.get("gang") else None
    )

    def person(key: str) -> Employee | None:
        if not data.get(key):
            return None
        found = Employee.objects.filter(organization=organization, pk=_uuid(data[key]), is_active=True).first()
        if found is None:
            raise _invalid(key, "Choose a person of the register.", "রেজিস্টারের একজনকে বাছুন।", "not_found")
        return found

    if via == ReqVia.OFFICE and not for_others:
        raise PermissionDeniedError()
    if gang is not None and not for_others and gang.office_id != office.pk:
        raise _invalid("gang", "Choose a gang of this store.", "এই স্টোরের একটি গ্যাং বাছুন।", "not_found")
    requester = person("requester")
    if requester is not None and not for_others and requester.user_id != actor.pk:
        raise PermissionDeniedError()  # writing for somebody else needs its own right (D-BR-048 (10))
    collector = person("collector")
    if collector is not None and not for_others and collector.office_id != office.pk:
        raise _invalid("collector", "Choose a person of this store.", "এই স্টোরের একজনকে বাছুন।", "not_found")
    if collector is not None and not (collector.email or collector.mobile) and services_code.asks_receiver(office):
        raise _invalid(
            "collector",
            "The collector has no e-mail or mobile number, so the collection code cannot reach them.",
            "সংগ্রহকারীর ই-মেইল বা মোবাইল নম্বর নেই, তাই সংগ্রহ কোড পাঠানো যাবে না।",
            "collector_no_contact",
        )
    return {
        "via": via, "gang": gang, "requester_employee": requester, "collector": collector,
        "work_type": parsed["work_type"] if parsed else None, "line_side": parsed["line_side"] if parsed else [],
        "km_from": parsed["km_from"] if parsed else None, "km_to": parsed["km_to"] if parsed else None,
        "work_desc_bn": parsed["work_desc_bn"] if parsed else "",
    }  # fmt: skip


# ---------------------------------------------------------------- draft, submit
@transaction.atomic
def create_requisition(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> Requisition:
    """A draft requisition to a store. `via` OFFICE is the keeper writing it for `requester` (a person of the register)."""
    if office.warehouse_id is None or office.organization_id != organization.pk:
        raise NotFoundError()
    header = _header(actor, organization, office, data)
    if header["via"] == ReqVia.OFFICE and not has_permission(actor, organization, "br.req.raise_for"):
        raise PermissionDeniedError()  # writing a requisition for somebody else needs its own right (D-BR-048 (10))
    requisition = requisitions.create(
        actor, organization, office.warehouse_id,
        {"purpose": str(data.get("purpose", ""))[:500], "required_by": data.get("required_by") or None},
        _asked(organization, office, list(data.get("lines") or [])),
    )  # fmt: skip
    BrReqInfo.objects.create(
        organization=organization, requisition=requisition, office=office, created_by=actor, updated_by=actor, **header
    )
    _record(actor, "created", requisition, organization, via=header["via"])
    who = header["requester_employee"]
    if header["via"] == ReqVia.OFFICE and who is not None and who.user_id and who.user_id != actor.pk:
        emit("br.req.raised_for", office=office, actor=actor, ref=("workflow.requisition", requisition.number),
             context={"requester_user_id": str(who.user_id), "office": office.display_code})  # fmt: skip
    return requisition


@transaction.atomic
def update_requisition(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> Requisition:
    info = _info(organization, pk, lock=True)
    header = _header(actor, organization, info.office, {**_current(info), **data})
    requisition = requisitions.update(
        actor, organization, pk, _version(pk),
        {k: data[k] for k in ("purpose", "required_by") if k in data},
        _asked(organization, info.office, data["lines"]) if "lines" in data else None,
    )  # fmt: skip
    for name, value in header.items():
        setattr(info, name, value)
    info.updated_by = actor
    info.save()
    _record(actor, "updated", requisition, organization)
    return requisition


def _current(info: BrReqInfo) -> dict[str, Any]:
    return {
        "via": info.via, "gang": str(info.gang_id) if info.gang_id else "",
        "requester": str(info.requester_employee_id) if info.requester_employee_id else "",
        "collector": str(info.collector_id) if info.collector_id else "",
        "work": {"work_type": str(info.work_type_id) if info.work_type_id else "", "line_side": info.line_side,
                 "km_from": info.km_from, "km_to": info.km_to, "description": info.work_desc_bn or "-"},
    }  # fmt: skip


def _ensure_pickable(organization: Organization, office: Office) -> None:
    """A BR store keeps its stock where it was received (the receiving place, D-BR-030). Core holds and issues only from
    pickable places, so the store's receiving place is made pickable the first time a requisition is sent."""
    from apps.warehouses.models import Location, SystemLocation
    from apps.warehouses.services import update_location

    for place in Location.objects.filter(
        warehouse_id=str(office.warehouse_id), system_type=SystemLocation.RECEIVING, is_pickable=False
    ):
        update_location(None, place, {"is_pickable": True})


@transaction.atomic
def submit(actor: User, organization: Organization, pk: uuid.UUID) -> Requisition:
    """Send it to the approver of the rule book (`rulebook.py`, `requisition`): the Store In-Charge, or the AEN/SAEN
    when the In-Charge wrote it. With the In-Charge's approval switched off for this store (13.4) the lines within their
    limit go straight to the store, and only the lines above it wait, for the AEN/SAEN."""
    info = _info(organization, pk, lock=True)
    if info.requisition.requester_id != actor.pk:
        raise PermissionDeniedError()
    _ensure_pickable(organization, info.office)
    wrote = rulebook.writers(actor.pk, info.created_by_id, info.updated_by_id)
    found = rulebook.prepare(actor, organization, "requisition", info.office, written_by=wrote)
    straight = not found
    if straight and (over := _over(info)):
        steps = rulebook.above_limit(info.office, max(c.times for c in over.values()))
        found = rulebook.prepare(actor, organization, "requisition", info.office, written_by=wrote, over=steps)
    with rulebook.sending(found):
        requisition = requisitions.submit(actor, organization, pk, _version(pk), pre_approved=not found)
    _record(actor, "submitted", requisition, organization)
    if straight:
        if found:
            _let_go(actor, organization, pk, "straight")
        else:
            _record(actor, "straight", requisition, organization, state=requisition.state)
    _tell("br.req.created", _info(organization, pk), actor)
    return requisition


def _over(info: BrReqInfo) -> dict[int, services_limits.Check]:
    """The lines above their limit, by line number. This answer decides, so the person is locked."""
    return {n: c for n, c in services_limits.check_requisition(info, lock=True).items() if c.over}


def _let_go(
    actor: User, organization: Organization, pk: uuid.UUID, how: str, comment: str = "", level: str = ""
) -> Requisition | None:
    """The requisition waits for the AEN/SAEN because of some lines: the others never wait for them. They move to a
    requisition of their own, which is approved at once. None when there is nothing to let go."""
    info = _info(organization, pk)
    over = _over(info)
    lines = list(info.requisition.lines.order_by("line_no"))
    free = [x for x in lines if x.line_no not in over and x.approved_base_qty > 0]
    if not over or not free:
        return None
    made = requisitions.split_off(actor, organization, pk, [x.pk for x in free])
    BrReqInfo.objects.create(
        organization=organization, requisition=made, office=info.office, via=info.via,
        requester_employee=info.requester_employee, gang=info.gang, work_type=info.work_type, line_side=info.line_side,
        km_from=info.km_from, km_to=info.km_to, work_desc_bn=info.work_desc_bn, collector=info.collector,
        split_from=info, created_by=info.created_by, updated_by=info.updated_by,
    )  # fmt: skip
    requisitions.approved(actor, organization, made.pk, comment)
    made.refresh_from_db()
    _record(actor, "split", info.requisition, organization, to=made.number, lines=len(free))
    _record(
        actor,
        how,
        made,
        organization,
        state=made.state,
        split_from=info.requisition.number,
        comment=comment,
        level=level,
    )
    return made


def _sent_with(actor: User, organization: Organization, client_key: str) -> Requisition | None:
    if not client_key:
        return None
    found = (
        BrReqInfo.objects.filter(organization=organization, created_by=actor, client_key=client_key)
        .select_related("requisition")
        .first()
    )
    return found.requisition if found else None


def send_new(
    actor: User, organization: Organization, office: Office, data: dict[str, Any], client_key: str = ""
) -> Requisition:
    """Write and send in one step (the phone, 9.2): either both happened or neither. The same `client_key` again, after
    an answer that got lost, gives back the requisition that was sent."""
    if (before := _sent_with(actor, organization, client_key)) is not None:
        return before
    try:
        with transaction.atomic():
            made = create_requisition(actor, organization, office, data)
            BrReqInfo.objects.filter(requisition=made).update(client_key=client_key)
            return submit(actor, organization, made.pk)
    except IntegrityError:  # the same press arrived twice at once: the other one won
        if (before := _sent_with(actor, organization, client_key)) is None:
            raise InvalidState() from None  # the key belongs to something else
        return before


@transaction.atomic
def send_again(
    actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any], client_key: str = ""
) -> Requisition:
    """Change a requisition that was sent back and send it again, in one step. The key of the first send stays, so a
    late repeat of that one still finds its requisition."""
    info = _info(organization, pk, lock=True)
    if client_key and info.resend_key == client_key and info.created_by_id == actor.pk:
        return info.requisition
    update_requisition(actor, organization, pk, data)
    BrReqInfo.objects.filter(pk=info.pk).update(resend_key=client_key)
    return submit(actor, organization, pk)


@transaction.atomic
def cancel(actor: User, organization: Organization, pk: uuid.UUID) -> Requisition:
    info = _info(organization, pk, lock=True)
    requisition = requisitions.cancel(actor, organization, pk, _version(pk))
    _not_ready(info)
    _record(actor, "cancelled", requisition, organization)
    return requisition


# ---------------------------------------------------------------- the approver's answers
def _instance(organization: Organization, pk: uuid.UUID) -> ApprovalInstance:
    found = (
        ApprovalInstance.objects.for_org(organization)
        .filter(document_type=requisitions.APPROVAL_TYPE, document_id=pk, status=InstanceStatus.PENDING)
        .first()
    )
    if found is None:
        raise InvalidState()
    return found


def _line_map(requisition: Requisition) -> dict[int, RequisitionLine]:
    return {x.line_no: x for x in requisition.lines.select_related("item__base_uom")}


def _level(actor: User, organization: Organization, info: BrReqInfo) -> str:
    """Who answered, for the status line: the In-Charge of the store, or somebody above."""
    return "incharge" if holders.is_in_charge(actor, organization, info.office) else "above"


@transaction.atomic
def approve(
    actor: User, organization: Organization, pk: uuid.UUID, quantities: dict[str, Any] | None = None, comment: str = ""
) -> Requisition:
    """Approve, with a quantity per line (by line number) not above what was asked; lines left out are approved as asked."""
    info = visible(actor, organization, pk)
    lines = _line_map(info.requisition)
    ft = _ft_in(organization)
    wanted: dict[uuid.UUID, Decimal] = {}
    for key, raw in (quantities or {}).items():
        line = lines.get(int(key)) if str(key).isdigit() else None
        if line is None:
            raise _invalid("quantities", "Unknown line.", "অজানা লাইন।", "not_found")
        try:
            qty = (
                _quantity(line.item, raw, ft) if Decimal(str(raw or 0)) != 0 or line.item.base_uom.code in ft else ZERO
            )
        except (ValueError, InvalidOperation):
            qty = ZERO if str(raw).strip() in ("0", "") else None  # type: ignore[assignment]
        if qty is None:
            raise _invalid(f"quantities.{key}", "The quantity is not valid.", "পরিমাণ সঠিক নয়।", "number")
        wanted[line.pk] = qty
    if wanted:
        requisitions.set_approved(actor, organization, pk, wanted)
    instance = _instance(organization, pk)
    level = _level(actor, organization, info)
    engine.act(actor, organization, instance.pk, "APPROVE", comment)
    requisition = Requisition.objects.get(pk=pk)
    waits = requisition.state == RequisitionState.PENDING_APPROVAL  # above a limit: the AEN/SAEN decide too
    _record(
        actor, "passed_on" if waits else "approved", requisition, organization, state=requisition.state, comment=comment,
        level=level,
    )  # fmt: skip
    if not waits:
        _tell("br.req.approved", info, actor)
    elif (
        made := _let_go(actor, organization, pk, "approved", comment, level)
    ) is not None:  # the rest does not wait for them
        _tell("br.req.approved", _info(organization, made.pk), actor)
    return requisition


def on_core_approved(organization_id: uuid.UUID, requisition_id: uuid.UUID, **_: Any) -> None:
    """An approval made in core's inbox (not through BR's own button) also tells the requester (`br.req.approved`).
    BR's own approval writes an audit row with the final state and tells at once; this skips those."""
    from core.audit.models import AuditLog

    info = (
        BrReqInfo.objects.filter(organization_id=organization_id, requisition_id=requisition_id)
        .select_related("requisition", "office")
        .first()
    )
    if info is None or info.requisition.state == RequisitionState.PENDING_APPROVAL:
        return
    told = AuditLog.objects.filter(
        action__in=("br_store.req.approved", "br_store.req.straight"),
        object_id=requisition_id,
        changes__after__state=info.requisition.state,
    )
    if not told.exists():
        _tell("br.req.approved", info, None)


def register() -> None:
    from core.common import events

    events.subscribe("requisition.approved", on_core_approved)


@transaction.atomic
def send_back(actor: User, organization: Organization, pk: uuid.UUID, comment: str) -> Requisition:
    info = visible(actor, organization, pk)
    engine.act(actor, organization, _instance(organization, pk).pk, "RETURN", comment)
    _record(
        actor, "sent_back", info.requisition, organization, comment=comment, level=_level(actor, organization, info)
    )
    _tell("br.req.sent_back", info, actor, reason=comment)
    return Requisition.objects.get(pk=pk)


@transaction.atomic
def reject(actor: User, organization: Organization, pk: uuid.UUID, comment: str) -> Requisition:
    info = visible(actor, organization, pk)
    engine.act(actor, organization, _instance(organization, pk).pk, "REJECT", comment)
    _record(actor, "rejected", info.requisition, organization, comment=comment, level=_level(actor, organization, info))
    _tell("br.req.rejected", info, actor, reason=comment)
    return Requisition.objects.get(pk=pk)


def answer_from_inbox(
    actor: User, organization: Organization, instance_id: uuid.UUID, action: str, comment: str
) -> ApprovalInstance:
    """The Approvals inbox answers a BR requisition through the same functions as the requisition page, so the audit
    row and the messages are not skipped; any other document goes straight to the engine."""
    instance = ApprovalInstance.objects.for_org(organization).filter(pk=instance_id).first()
    if (
        instance is not None
        and instance.document_type == requisitions.APPROVAL_TYPE
        and BrReqInfo.objects.filter(organization=organization, requisition_id=instance.document_id).exists()
    ):
        pk = instance.document_id
        if action == "APPROVE":
            approve(actor, organization, pk, None, comment)
        elif action == "RETURN":
            send_back(actor, organization, pk, comment)
        else:
            reject(actor, organization, pk, comment)
        return ApprovalInstance.objects.get(pk=instance_id)
    return engine.act(actor, organization, instance_id, action, comment)


def forward_targets(actor: User, organization: Organization, pk: uuid.UUID) -> list[User]:
    """The approvers one level above the caller who may be handed this requisition (empty while delegation is off)."""
    info = visible(actor, organization, pk)
    instance = _instance(organization, pk)
    ctx = workflow_registry.ResolveContext(
        organization,
        requisitions.APPROVAL_TYPE,
        pk,
        info.requisition.warehouse_id,
        info.requisition.requester_id,
        info.requisition.org_unit_id,
    )
    sub = set(org_approvals.sub_division(ctx))
    # One level up each time (D-BR-074): the In-Charge to the sub-division, then an AEN/SAEN to the division (DEN).
    named = set(org_approvals.division(ctx)) if actor.pk in sub else sub
    return [u for u in engine.delegates(actor, organization, instance.pk) if u.pk in named]


@transaction.atomic
def forward(
    actor: User, organization: Organization, pk: uuid.UUID, to: uuid.UUID | None = None, comment: str = ""
) -> Requisition:
    """Hand the approval one level up: In-Charge to AEN/SAEN, AEN/SAEN to DEN. The one handed to must be one of `forward_targets`."""
    info = visible(actor, organization, pk)
    targets = forward_targets(actor, organization, pk)
    if not targets:
        raise _invalid(
            "to", "Nobody above can take it. Handing over may be off.", "ওপরে কেউ নেই বা হস্তান্তর বন্ধ।", "no_target"
        )
    chosen = next((u for u in targets if u.pk == to), targets[0] if to is None else None)
    if chosen is None:
        raise _invalid("to", "Choose one of the approvers above you.", "ওপরের একজন অনুমোদনকারীকে বাছুন।", "not_found")
    engine.act(actor, organization, _instance(organization, pk).pk, "DELEGATE", comment, delegate_to=chosen.pk)
    info.forwarded_at = timezone.now()
    info.save(update_fields=["forwarded_at", "updated_at"])
    _record(actor, "forwarded", info.requisition, organization, to=str(chosen.pk))
    return Requisition.objects.get(pk=pk)


# ---------------------------------------------------------------- the store: ready, the code, the stock out
def _at_store(actor: User, organization: Organization, pk: uuid.UUID) -> BrReqInfo:
    """The requisition, for a person who hands out at its own store. Following it (as the collector, say) is not enough,
    whatever the person may do at another store."""
    info = visible(actor, organization, pk)
    if not org_selectors.office_qs(actor, organization, ISSUE).filter(pk=info.office_id).exists():
        raise NotFoundError()
    return info


def _wanted(organization: Organization, requisition: Requisition, given: dict[str, Any] | None) -> dict[int, Decimal]:
    """What is to be handed out, by line number: the quantities given, or everything that is held."""
    lines = _line_map(requisition)
    if not given:
        held: dict[uuid.UUID, Decimal] = {}
        for r in fulfilment.held(organization, requisition):
            held[r.item_id] = held.get(r.item_id, ZERO) + r.qty - r.used
        out = {}
        for number, line in sorted(lines.items()):
            qty = min(line.approved_base_qty - line.issued_base_qty, held.get(line.item_id, ZERO))
            if qty > 0:
                held[line.item_id] -= qty
                out[number] = qty
        if not out:
            raise UnprocessableError(
                "There is no stock to issue.", message_bn="ইস্যু করার মতো মজুত নেই।", code="insufficient_stock"
            )
        return out
    ft = _ft_in(organization)
    out = {}
    for key, raw in given.items():
        found = lines.get(int(key)) if str(key).isdigit() else None
        if found is None:
            raise _invalid("quantities", "Unknown line.", "অজানা লাইন।", "not_found")
        if str(raw).strip() in ("0", ""):
            continue  # this line stays for the next time
        try:
            out[found.line_no] = _quantity(found.item, raw, ft)
        except ValueError:
            raise _invalid(f"quantities.{key}", "The quantity is not valid.", "পরিমাণ সঠিক নয়।", "number") from None
    if not out:
        raise _invalid("quantities", "Enter a quantity.", "পরিমাণ দিন।", "required")
    return out


def _picks(organization: Organization, requisition: Requisition, wanted: dict[int, Decimal]) -> list[fulfilment.Pick]:
    """Which held stock each quantity is taken from; refused when a line asks for more than is held for it."""
    lines = _line_map(requisition)
    rows = fulfilment.held(organization, requisition)
    left = {r.pk: r.qty - r.used for r in rows}
    picks = []
    for number, want in wanted.items():
        line = lines[number]
        too_much = want > line.approved_base_qty - line.issued_base_qty
        for r in rows:
            if want <= 0:
                break
            if r.item_id != line.item_id or left[r.pk] <= 0:
                continue
            take = min(want, left[r.pk])
            left[r.pk] -= take
            want -= take
            picks.append(
                fulfilment.Pick(
                    line.pk, r.location_id, take, r.lot_id, r.unit_id, pool_id=r.pool_id, grade_id=r.grade_id
                )
            )
        if want > 0 or too_much:
            raise _invalid(
                f"quantities.{number}",
                "More than is held for this line.",
                "এই লাইনে রাখা পরিমাণের বেশি।",
                "over_issued",
            )
    return picks


@transaction.atomic
def mark_ready(
    actor: User, organization: Organization, pk: uuid.UUID, quantities: dict[str, Any] | None = None
) -> BrReqInfo:
    """The keeper has put the items ready: everything that is held, or the quantities given per line number (the rest
    stays approved and held for the next time). The requester is told (`br.req.ready`). No stock moves yet. Marked again
    with other quantities, those count, a code sent before is worth nothing, and the requester is not told twice."""
    _at_store(actor, organization, pk)
    requisition = Requisition.objects.select_for_update().get(pk=pk)
    info = _info(organization, pk, lock=True)
    if requisition.state not in fulfilment.OPEN:
        raise InvalidState()
    wanted = _wanted(organization, requisition, quantities)
    _picks(organization, requisition, wanted)
    again = info.ready_at is not None
    info.ready_at, info.ready_by, info.otp_challenges = timezone.now(), actor, {}
    info.ready_qty = {str(n): str(qty) for n, qty in wanted.items()}
    info.save()
    _record(actor, "ready", requisition, organization, quantities=info.ready_qty)
    if not again:
        _tell("br.req.ready", info, actor)
    return info


def summary(info: BrReqInfo) -> dict[str, str]:
    """What the code message says: for whom, how many items and the main one, in both languages."""
    lines = _line_map(info.requisition)
    given = [
        (lines[int(n)].item, Decimal(q), lines[int(n)].item.base_uom.code)
        for n, q in sorted(info.ready_qty.items(), key=lambda x: int(x[0]))
    ]
    person = info.requester_employee
    asked_by = info.requisition.requester.display_name
    count = str(len(given))
    return {
        "who_bn": (person.name_bn or person.name_en) if person else asked_by,
        "who_en": (person.name_en or person.name_bn) if person else asked_by,
        "items_bn": f"{bangla_digits(count)}টি মাল: {item_words(given[:1], 'bn')}",
        "items_en": f"{count} item(s): {item_words(given[:1], 'en')}",
    }


def _code_paper(info: BrReqInfo) -> services_code.CodePaper:
    def keep(asked: dict[str, Any]) -> None:
        BrReqInfo.objects.filter(pk=info.pk).update(otp_challenges=asked)
        info.otp_challenges = asked

    pk = str(info.requisition_id)
    return services_code.CodePaper(
        "REQ_COLLECT", f"req-out:{pk}", ("workflow.requisition", pk), info.office,
        info.collector or info.requester_employee, summary(info), info.otp_challenges, keep,
    )  # fmt: skip


def _is_ready(info: BrReqInfo) -> bool:
    return info.ready_at is not None and info.requisition.state in fulfilment.OPEN


@transaction.atomic
def request_otp(actor: User, organization: Organization, pk: uuid.UUID, *, ip: str | None = None) -> dict[str, Any]:
    """Send the code that lets the prepared items go, exactly as for a direct stock out (`services_code`)."""
    _at_store(actor, organization, pk)
    info = _info(organization, pk, lock=True)
    if not _is_ready(info):
        raise InvalidState()
    answer = services_code.send(actor, _code_paper(info), ip=ip)
    if answer["otp_required"]:
        _record(actor, "otp_sent", info.requisition, organization, roles=sorted(answer["challenges"]))
    return answer


def confirm(
    actor: User, organization: Organization, pk: uuid.UUID, codes: dict[str, dict[str, str]] | None = None
) -> BrReqIssue:
    """Check the code(s), then post what was put ready. The posting, the challan number and the audit entry are one
    transaction; two confirmations post it once (the second is a 409)."""
    info = _at_store(actor, organization, pk)
    if not _is_ready(info):
        raise InvalidState()
    services_code.check(actor, _code_paper(info), codes or {})
    return _post(actor, organization, pk)


@transaction.atomic
def _post(actor: User, organization: Organization, pk: uuid.UUID) -> BrReqIssue:
    requisition = Requisition.objects.select_for_update().get(pk=pk)  # the lock first: a double click waits here
    info = _info(organization, pk, lock=True)
    if not _is_ready(info):
        raise InvalidState()
    picks = _picks(organization, requisition, {int(n): Decimal(q) for n, q in info.ready_qty.items()})
    count = requisition.issues.count() + 1
    row = fulfilment.issue(actor, organization, pk, picks, f"br-req-{pk.hex}-{count}")
    challan = engine_challan(organization, info.office)
    who, at = services_code.who_confirmed(info.otp_challenges) or (None, None)
    made = BrReqIssue.objects.create(
        organization=organization, issue=row, requisition=requisition, challan_no=challan, ready_at=info.ready_at,
        collected_at=timezone.now(), confirmed_by=who, confirmed_at=at, created_by=actor, updated_by=actor,
    )  # fmt: skip
    fulfilment.confirm_issue(actor, requisition, row.pk, "CODE")  # core: this one was handed over
    _not_ready(info)
    _record(actor, "issued", requisition, organization, challan_no=challan, state=Requisition.objects.get(pk=pk).state)
    return made


def _not_ready(info: BrReqInfo) -> None:
    info.ready_at, info.ready_by, info.ready_qty, info.otp_challenges = None, None, {}, {}
    info.save()


@transaction.atomic
def deny(actor: User, organization: Organization, pk: uuid.UUID) -> BrReqInfo:
    """The In-Charge says "not my instruction": the items go back on the shelf and the keeper is told. The requisition
    stays approved. Only who is the In-Charge of the store now."""
    visible(actor, organization, pk)
    info = _info(organization, pk, lock=True)
    if actor.pk not in {x.pk for x in services_code.in_charge(info.office)}:
        raise PermissionDeniedError()
    if not _is_ready(info):
        raise InvalidState()
    keeper, words = str(info.ready_by_id or ""), summary(info)
    _not_ready(info)
    _record(actor, "denied", info.requisition, organization)
    emit(
        "br.direct_out.denied", office=info.office, actor=actor, ref=("workflow.requisition", str(pk)),
        context={"subject_user_id": keeper, **words},
    )  # fmt: skip
    return info


@transaction.atomic
def issue_of_the_past(actor: User, organization: Organization, pk: uuid.UUID) -> BrReqIssue:
    """For the demo seeder only: a stock out that is over, with nobody left to answer a code. Refused outside demo
    mode."""
    if not getattr(settings, "BR_DEMO_MODE", False):
        raise PermissionDeniedError()
    mark_ready(actor, organization, pk)
    return _post(actor, organization, pk)


# ---------------------------------------------------------------- return of unused items
def returned_qty(line: RequisitionLine) -> Decimal:
    return selectors.standing(BrReturn.objects.filter(line=line)).aggregate(t=Sum("qty"))["t"] or ZERO


def asked_back_qty(line: RequisitionLine) -> Decimal:
    """What a requester said on the phone will come back and the store has not answered yet."""
    waiting = BrReturnRequest.objects.filter(line=line, state=ReturnRequestState.WAITING)
    return waiting.aggregate(t=Sum("qty"))["t"] or ZERO


@transaction.atomic
def create_return(
    actor: User, organization: Organization, pk: uuid.UUID, line_no: int, qty: Any, grade_back: str, reason: str = ""
) -> BrReturn:
    """Unused items come back against one line: not more than was issued less what already came back. The stock goes
    to RETURNED (the keeper checks it); the grade says what condition it is in."""
    visible(actor, organization, pk)
    requisition = Requisition.objects.select_for_update().get(pk=pk)
    line = _line_map(requisition).get(int(line_no))
    if line is None:
        raise NotFoundError()
    grade = StockGrade.objects.for_org(organization).filter(code=str(grade_back).upper(), is_active=True).first()
    if grade is None:
        raise _invalid("grade", "Choose the condition.", "অবস্থা বেছে নিন।", "grade")
    try:
        quantity = _quantity(line.item, qty, _ft_in(organization))
    except ValueError as error:
        raise _invalid("qty", "The quantity is not valid.", "পরিমাণ সঠিক নয়।", str(error)) from None
    # a request from the phone is answered as one: what waits there is not booked a second time here
    room = line.issued_base_qty - returned_qty(line) - asked_back_qty(line)
    if quantity > room:
        raise ValidationFailed(
            f"At most {room} can still be returned.", message_bn="এর বেশি ফেরত দেওয়া যাবে না।",
            details=[{"field": "qty", "code": "over_returned", "message": f"At most {room}."}],
        )  # fmt: skip
    pool_id = (
        TransactionLine.objects.filter(txn__in=requisition.issues.values("transaction_id"), item=line.item)
        .order_by("-id")
        .values_list("pool_id", flat=True)
        .first()
    )  # back to the category it was issued from
    who = masterdata_services.party_for(
        requisition.employee or requisition.requester, organization=organization, actor=actor
    )
    document = drafts.create(
        RETURN_KIND, actor, organization, requisition.warehouse_id,
        {"counterparty_id": who.pk, "reference_no": requisition.number, "remarks": reason[:500]},
        [drafts.DocumentLine(item_id=line.item_id, qty=quantity, pool_id=pool_id, grade_id=grade.pk, remarks=reason[:500])],
    )  # fmt: skip
    version = str(document.version)
    document, _ = drafts.post(RETURN_KIND, actor, organization, document.pk, version, f"br-return-{document.pk.hex}")
    made = BrReturn.objects.create(
        organization=organization,
        document=document,
        requisition=requisition,
        line=line,
        qty=quantity,
        grade=grade,
        reason=reason[:300],
        created_by=actor,
        updated_by=actor,
    )
    _record(actor, "returned", requisition, organization, line=line.line_no, qty=str(quantity), grade=grade.code)
    return made


def issue_returned_qty(issue: Any, item_id: uuid.UUID) -> Decimal:
    rows = selectors.standing(BrReturn.objects.filter(issue=issue, item_id=item_id))
    return rows.aggregate(t=Sum("qty"))["t"] or ZERO


@transaction.atomic
def create_issue_return(
    actor: User, organization: Organization, issue_document_id: uuid.UUID, item_id: Any, qty: Any, grade_back: str,
    reason: str = "",
) -> BrReturn:  # fmt: skip
    """D-BR-054: unused material comes back from a direct stock out (named by its document). Not more than was issued
    less what already came back; the stock goes to RETURNED in the category it left. Store people of that office only.
    """
    info = (
        BrIssueInfo.objects.select_for_update(of=("self",))
        .select_related("office", "employee", "document")
        .filter(organization=organization, document_id=issue_document_id, stage=IssueStage.POSTED)
        .first()
    )
    if info is None or not org_selectors.office_qs(actor, organization, RECEIVE).filter(pk=info.office_id).exists():
        raise NotFoundError()
    lines = list(info.document.lines.filter(item_id=_uuid(item_id)).select_related("item"))
    if not lines:
        raise _invalid(
            "item", "This item was not issued on that challan.", "এই চালানে আইটেমটি ইস্যু হয়নি।", "not_issued"
        )
    item = lines[0].item
    grade = StockGrade.objects.for_org(organization).filter(code=str(grade_back).upper(), is_active=True).first()
    if grade is None:
        raise _invalid("grade", "Choose the condition.", "অবস্থা বেছে নিন।", "grade")
    try:
        quantity = _quantity(item, qty, _ft_in(organization))
    except ValueError as error:
        raise _invalid("qty", "The quantity is not valid.", "পরিমাণ সঠিক নয়।", str(error)) from None
    room = sum((x.qty for x in lines), ZERO) - issue_returned_qty(info, item.pk)
    if quantity > room:
        raise ValidationFailed(
            f"At most {room} can still be returned.", message_bn="এর বেশি ফেরত দেওয়া যাবে না।",
            details=[{"field": "qty", "code": "over_returned", "message": f"At most {room}."}],
        )  # fmt: skip
    document = drafts.create(
        RETURN_KIND, actor, organization, info.document.warehouse_id,
        {"counterparty_id": info.document.counterparty_id, "reference_no": info.challan_no, "remarks": reason[:500]},
        [drafts.DocumentLine(item_id=item.pk, qty=quantity, pool_id=lines[0].pool_id, grade_id=grade.pk, remarks=reason[:500])],
    )  # fmt: skip
    document, _ = drafts.post(
        RETURN_KIND, actor, organization, document.pk, str(document.version), f"br-return-{document.pk.hex}"
    )
    made = BrReturn.objects.create(
        organization=organization, document=document, issue=info, item=item, qty=quantity, grade=grade,
        reason=reason[:300], created_by=actor, updated_by=actor,
    )  # fmt: skip
    audit.record(
        actor, "br_store.direct_out.returned", info.document,
        {"after": {"item": str(item.pk), "qty": str(quantity), "grade": grade.code}}, organization=organization,
    )  # fmt: skip
    return made


_ = (inventory_selectors, WorkType)
