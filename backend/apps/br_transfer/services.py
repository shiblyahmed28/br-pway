# ruff: noqa: E501
"""br_transfer: store-to-store transfer (docs/modules/br_transfer.md).

Request (the store lacks material) -> order (the AEN/SAEN, or the DEN across sub-divisions, picks a source store with
spare stock; core writes and holds the transfer) -> dispatch (carrier, challan and gate pass; the Store In-Charge
first when the `transfer_dispatch` switch is on) -> on the road (core in-transit state) -> inspection when required
-> receive. A shortage (sent less received) goes up the damage chain at the source store and is written off in core
on approval. Every stock change is a core transfer step; BR writes no ledger rows."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation
from types import SimpleNamespace
from typing import Any

from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone

from apps.br_comms.notify.services import emit
from apps.br_items import selectors as item_selectors
from apps.br_org import approvals as org_approvals
from apps.br_org import selectors as org_selectors
from apps.br_org import services as org_services
from apps.br_org.models import Employee, Office
from apps.br_store import chains, policy
from apps.br_store import services_req as store_requisitions
from apps.br_store.services_out import Line, _allocate, _invalid, _is_incharge, _quantity, _uuid, engine_challan
from apps.inventory.models import InventoryBalance, StockGrade, StockPool, StockTransfer, TransferState
from apps.inventory.services import transfers as core
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Item, Tracking
from apps.workflow import registry as workflow_registry
from apps.workflow.models import ApprovalInstance, InstanceStatus
from apps.workflow.services import engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import (
    InvalidState,
    NotFoundError,
    PermissionDeniedError,
    UnprocessableError,
)
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors
from core.settings_registry import services as settings_services

from .models import (
    InspectionResult,
    InspectionStatus,
    RequestStatus,
    TransferInspection,
    TransferOrderInfo,
    TransferRequest,
    TransferRequestLine,
    TransferStage,
)

REQUEST_PERM, ORDER_PERM = "br.transfer.request", "br.transfer.order"
DISPATCH_PERM, RECEIVE_PERM, INSPECT_PERM = "br.transfer.dispatch", "br.transfer.receive", "br.transfer.inspect"
INSPECT_APPROVE_PERM = "br.transfer.inspect_approve"
REPORT_OWNER = "br_transfer.inspection"  # core files: photos and papers of an inspection report
APPROVER_POSTS_SETTING = "br.transfer.inspect_approver_posts"
DAMAGE_APPROVE, INCHARGE_APPROVE = "br.damage.approve", "br.store.approve"
DISPATCH_TYPE, SHORTAGE_TYPE = "br_transfer_dispatch", "br_transfer_shortage"
REQUEST_SERIES, GATEPASS_SERIES = "br.transfer_request", "br.gatepass"
ZERO = Decimal(0)
VIEW_PERMS = (
    "br.transfer.view",
    REQUEST_PERM,
    ORDER_PERM,
    DISPATCH_PERM,
    RECEIVE_PERM,
    INSPECT_PERM,
    INSPECT_APPROVE_PERM,
)


def _record(actor: User | None, action: str, subject: Any, organization: Organization, **after: Any) -> None:
    audit.record(actor, f"br_transfer.{action}", subject, {"after": after} if after else {}, organization=organization)


def _words(info: TransferOrderInfo) -> dict[str, str]:
    """What every message about an order may say, in both languages."""
    return {
        "challan_no": info.challan_no, "qty": str(info.shortage_qty or info.qty), "uom": info.item.base_uom.code,
        "source_name_bn": info.source.name_bn, "source_name_en": info.source.name_en or info.source.name_bn,
        "destination_name_bn": info.destination.name_bn, "destination_name_en": info.destination.name_en or info.destination.name_bn,
        "item_name_bn": info.item.name_bn, "item_name_en": info.item.name_en or info.item.name_bn,
    }  # fmt: skip


def _store(organization: Organization, office: Office | None) -> Office:
    if office is None or office.warehouse_id is None or office.organization_id != organization.pk:
        raise NotFoundError()
    return office


def _reach(actor: User, organization: Organization, *perms: str) -> list[uuid.UUID]:
    found: set[uuid.UUID] = set()
    for perm in perms:
        found.update(org_selectors.office_qs(actor, organization, perm).values_list("pk", flat=True))
    return list(found)


# ---------------------------------------------------------------- the finder
def distances(organization: Organization, to: Office, offices: Iterable[Office]) -> dict[uuid.UUID, float]:
    """Kilometres in a straight line. An office stands where the map puts it: its own place, else its station."""
    from apps.br_map.selectors import office_points
    from apps.br_map.sources import haversine_km

    points = office_points(organization)
    if to.pk not in points:
        return {}
    return {o.pk: round(haversine_km(points[to.pk], points[o.pk]), 1) for o in offices if o.pk in points}


def _spare_rows(
    organization: Organization, offices: list[Office], item: Item, grade: StockGrade, pool: StockPool | None
) -> list[dict[str, Any]]:
    """Free (on hand less held) stock per office and pool, less the reorder level, never below zero (rule 1)."""
    rows = InventoryBalance.objects.filter(
        organization=organization, warehouse_id__in=[o.warehouse_id for o in offices], item=item, grade=grade,
        status__code="AVAILABLE", lot__isnull=True, unit__isnull=True,
    )  # fmt: skip
    if pool is not None:
        rows = rows.filter(pool=pool)
    by_wh = {o.warehouse_id: o for o in offices}
    found = []
    for row in rows.values("warehouse_id", "pool_id", "pool__code").annotate(s_free=Sum(F("on_hand") - F("reserved"))):
        free = row["s_free"] or ZERO
        office = by_wh[row["warehouse_id"]]
        level = item_selectors.reorder_level(item.pk, row["pool_id"], office.pk) or ZERO
        found.append({"office": office, "pool": row["pool__code"], "pool_id": row["pool_id"], "free": free,
                      "reorder": level, "spare": max(free - level, ZERO)})  # fmt: skip
    return found


def availability(
    actor: User,
    organization: Organization,
    item: Item,
    grade: StockGrade,
    qty: Decimal,
    pool: StockPool | None = None,
    for_office: Office | None = None,
) -> list[dict[str, Any]]:
    """The stores in the caller's reach that hold spare stock of the item, most spare first, then nearest (straight line
    from `for_office`). Only offices the caller may order for; a store outside the reach is never listed."""
    offices = [
        o for o in org_selectors.office_qs(actor, organization, ORDER_PERM).filter(warehouse__isnull=False)
        if for_office is None or o.pk != for_office.pk
    ]  # fmt: skip
    if not offices:
        return []
    away = distances(organization, for_office, offices) if for_office else {}
    found = []
    for row in _spare_rows(organization, offices, item, grade, pool):
        office = row["office"]
        found.append({
            "office": office.key, "office_name_bn": office.name_bn, "office_name_en": office.name_en, "pool": row["pool"],
            "free": row["free"], "reorder": row["reorder"], "spare": row["spare"], "covers": row["spare"] >= qty,
            "distance_km": away.get(office.pk),
        })  # fmt: skip
    return sorted(found, key=lambda r: (-r["spare"], r["distance_km"] is None, r["distance_km"] or 0, r["office"]))


def common_office(a: Office, b: Office) -> Office | None:
    """The lowest office whose subtree holds both (the sub-division, else the division, else the zone)."""
    up_a: list[uuid.UUID] = []
    node: Office | None = a
    while node is not None:
        up_a.append(node.pk)
        node = node.parent
    node = b
    while node is not None:
        if node.pk in up_a:
            return node
        node = node.parent
    return None


# ---------------------------------------------------------------- request
def _request_lines(organization: Organization, rows: Any) -> list[dict[str, Any]]:
    if not isinstance(rows, list) or not 1 <= len(rows) <= 50:
        raise _invalid("lines", "A request has 1 to 50 lines.", "লাইন সংখ্যা ১ থেকে ৫০।", "out_of_range")
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    pools = {p.code: p for p in StockPool.objects.for_org(organization).filter(is_active=True)}
    grades = {g.code: g for g in StockGrade.objects.for_org(organization).filter(is_active=True)}
    items = {
        i.pk: i
        for i in Item.objects.filter(
            organization=organization, pk__in={_uuid(r.get("item")) for r in rows if isinstance(r, dict)}
        ).select_related("base_uom")
    }
    out, seen = [], set()
    for n, row in enumerate(rows, start=1):
        row = row if isinstance(row, dict) else {}
        item = items.get(_uuid(row.get("item")))
        pool_code = str(row.get("pool") or "").upper()
        pool, grade = pools.get(pool_code), grades.get(str(row.get("grade", "")).upper())
        field = ""
        if item is None or item.tracking_mode != Tracking.BULK:
            field = "item"
        elif pool_code and pool is None:
            field = "pool"
        elif grade is None:
            field = "grade"
        if not field:
            assert item is not None and grade is not None
            try:
                qty = _quantity(item, row.get("qty"), ft_in)
            except ValueError:
                field = "qty"
            if (item.pk, pool.pk if pool else None, grade.pk) in seen:
                field = "item"
            seen.add((item.pk, pool.pk if pool else None, grade.pk))
        if field:
            raise _invalid(f"lines[{n}].{field}", "This line is not valid.", "লাইনটি সঠিক নয়।", field)
        out.append({"item": item, "pool": pool, "grade": grade, "qty": qty})
    return out


@transaction.atomic
def create_request(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> TransferRequest:
    """The store (`office`) tells its AEN/SAEN what it lacks. Nothing moves yet."""
    _store(organization, office)
    reason = str(data.get("reason", "")).strip()
    if not reason:
        raise _invalid("reason", "Say why the material is needed.", "কেন মালামাল প্রয়োজন তা লিখুন।", "required")
    needed_by = data.get("needed_by") or None
    lines = _request_lines(organization, data.get("lines"))
    day = timezone.localdate()
    number = settings_services.next_number(
        organization, REQUEST_SERIES, day, default_prefix="TRQ", warehouse_id=office.warehouse_id
    )
    request = TransferRequest.objects.create(
        organization=organization, no=number, office=office, reason=reason[:300], needed_by=needed_by,
        requisition_ref=str(data.get("requisition_ref", ""))[:60], created_by=actor, updated_by=actor,
    )  # fmt: skip
    TransferRequestLine.objects.bulk_create(
        [
            TransferRequestLine(
                organization=organization,
                request=request,
                item=x["item"],
                pool=x["pool"],
                grade=x["grade"],
                qty_needed=x["qty"],
                created_by=actor,
                updated_by=actor,
            )
            for x in lines
        ]
    )
    _record(actor, "requested", request, organization, no=number)
    ctx = SimpleNamespace(organization=organization)
    approvers = org_approvals.holders(ctx, org_approvals.ancestor(office, "SUBDIV"), ("AEN", "SAEN"))  # type: ignore[arg-type]
    emit("br.transfer.requested", office=office, actor=actor, ref=("br_transfer.request", str(request.pk)),
         context={"approver_user_ids": [str(u) for u in approvers], "office": office.display_code, "no": number})  # fmt: skip
    return request


def _request_state(request: TransferRequest) -> None:
    lines = list(request.lines.all())
    if all(x.qty_ordered >= x.qty_needed for x in lines):
        request.status = RequestStatus.ORDERED
    elif any(x.qty_ordered > 0 for x in lines):
        request.status = RequestStatus.PARTLY_ORDERED
    else:
        request.status = RequestStatus.OPEN


@transaction.atomic
def reject_request(actor: User, organization: Organization, pk: uuid.UUID, reason: str) -> TransferRequest:
    request = _request_for_order(actor, organization, pk)
    if request.status not in (RequestStatus.OPEN, RequestStatus.PARTLY_ORDERED):
        raise InvalidState()
    if not reason.strip():
        raise _invalid("reason", "Say why it is rejected.", "বাতিলের কারণ লিখুন।", "required")
    if TransferOrderInfo.objects.filter(request_line__request=request).exclude(stage=TransferStage.CANCELLED).exists():
        raise InvalidState(
            "Some of this request is already ordered.", message_bn="এই অনুরোধের কিছু অংশ আদেশ হয়ে গেছে।"
        )
    request.status, request.note, request.updated_by = RequestStatus.REJECTED, reason.strip()[:500], actor
    request.save()
    _record(actor, "request_rejected", request, organization, reason=reason)
    return request


def _request_for_order(actor: User, organization: Organization, pk: uuid.UUID) -> TransferRequest:
    """The request, locked, when its store is in the caller's order reach (else 404)."""
    request = (
        TransferRequest.objects.select_for_update(of=("self",))
        .filter(organization=organization, pk=pk, office__in=org_selectors.office_qs(actor, organization, ORDER_PERM))
        .select_related("office")
        .first()
    )
    if request is None:
        raise NotFoundError()
    return request


# ---------------------------------------------------------------- order
def _bn(text: str) -> str:
    """A BR paper is in Bangla digits (rule 10), whoever wrote the wording."""
    return text.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def order_text_template(organization: Organization) -> str:
    """The wording set in master settings ({item} {qty} {uom} {source} {destination}), or empty for the built-in one."""
    return str(settings_selectors.get("br.transfer.order_text_bn", org=organization) or "").strip()


def _order_text(organization: Organization, dest: Office, source: Office, item: Item, qty: Decimal) -> str:
    template = order_text_template(organization)
    values = {"item": item.name_bn or item.name_en, "qty": f"{qty:f}", "uom": item.base_uom.code,
              "source": source.name_bn, "destination": dest.name_bn}  # fmt: skip
    if template:
        try:
            return _bn(template.format(**values))
        except (KeyError, IndexError, ValueError):
            pass
    text = (f"{dest.name_bn} এর চাহিদা অনুযায়ী {values['item']} {values['qty']} {values['uom']} "
            f"{source.name_bn} থেকে {dest.name_bn}-এ স্থানান্তরের আদেশ দেওয়া হলো।")  # fmt: skip
    return _bn(text)


def _poster(actor: User, organization: Organization) -> str:
    from apps.br_org.models import BrRoleProfile
    from core.rbac.models import RoleAssignment

    role_ids = RoleAssignment.objects.filter(user=actor, role__organization=organization).values_list(
        "role_id", flat=True
    )
    posts = BrRoleProfile.objects.filter(role_id__in=list(role_ids), post__in=["DEN", "AEN", "SAEN"]).values_list(
        "post", flat=True
    )
    return next(iter(sorted(posts, key={"DEN": 0, "AEN": 1, "SAEN": 2}.get)), "")  # type: ignore[arg-type]


@transaction.atomic
def order(
    actor: User, organization: Organization, request_line_id: uuid.UUID, data: dict[str, Any]
) -> TransferOrderInfo:
    """`{source, qty, pool?, order_text?, carrier?, inspection?}`. The caller holds the post that covers both stores
    (the sub-division's AEN/SAEN, or the DEN when the stores are in different sub-divisions). Core writes the transfer
    and holds the stock; two orders can never take the same spare stock."""
    line = (
        TransferRequestLine.objects.select_for_update(of=("self",))
        .filter(organization=organization, pk=request_line_id)
        .select_related("request__office", "item__base_uom", "grade", "pool")
        .first()
    )
    if line is None:
        raise NotFoundError()
    request = _request_for_order(actor, organization, line.request_id)
    dest = _store(organization, request.office)
    if request.status not in (RequestStatus.OPEN, RequestStatus.PARTLY_ORDERED):
        raise InvalidState()
    source = _store(
        organization,
        Office.objects.filter(organization=organization, key=str(data.get("source", "")))
        .select_related("parent")
        .first(),
    )
    if source.pk == dest.pk:
        raise _invalid("source", "Choose another store.", "অন্য স্টোর বেছে নিন।", "same_office")
    reach = org_selectors.office_qs(actor, organization, ORDER_PERM)
    resolver = common_office(source, dest)
    if resolver is None or not reach.filter(pk=source.pk).exists():
        raise PermissionDeniedError(
            "This store is outside your sub-division. Ask the DEN (or the office that covers both stores) to order.",
            message_bn="এই স্টোর আপনার উপ-বিভাগের বাইরে। ডিইএনকে (বা উভয় স্টোরের দায়িত্বপ্রাপ্ত দপ্তরকে) আদেশ দিতে বলুন।",
        )
    item = line.item
    try:
        qty = _quantity(item, data.get("qty"), set(masterdata_selectors.ft_in_unit_codes(organization)))
    except ValueError:
        raise _invalid("qty", "Enter a quantity above zero.", "শূন্যের বেশি পরিমাণ লিখুন।", "qty") from None
    left = line.qty_needed - line.qty_ordered
    if qty > left:
        raise UnprocessableError(f"Only {left:f} is still needed.", message_bn=f"আর মাত্র {left:f} প্রয়োজন।", code="over_ordered",
                                 details=[{"field": "qty", "code": "over_ordered", "message": f"Only {left:f} is still needed."}])  # fmt: skip
    pool = (
        line.pool
        or StockPool.objects.for_org(organization)
        .filter(code=str(data.get("pool", "")).upper(), is_active=True)
        .first()
    )
    if pool is None:
        raise _invalid("pool", "Choose the stock category.", "স্টক ক্যাটাগরি বেছে নিন।", "pool")
    Office.objects.select_for_update().get(pk=source.pk)  # orders on one source take turns
    spare = next((r["spare"] for r in _spare_rows(organization, [source], item, line.grade, pool)), ZERO)
    if qty > spare:
        raise UnprocessableError(
            f"{source.display_code} has only {spare:f} to spare.", message_bn=f"{source.display_code} এ উদ্বৃত্ত আছে মাত্র {spare:f}।",
            code="over_spare", details=[{"field": "qty", "code": "over_spare", "message": f"Spare {spare:f}"}],
        )  # fmt: skip
    chunks = _allocate(organization, source, Line(item, pool, line.grade, qty))
    value = sum((q * c for _p, q, c in chunks), ZERO)
    text = str(data.get("order_text") or "").strip() or _order_text(organization, dest, source, item, qty)
    transfer = core.create(
        org_services.system_actor(), organization, source.warehouse_id, dest.warehouse_id,  # type: ignore[arg-type]
        {"remarks": text[:1000]},
        [core.TransferLine(item_id=item.pk, qty=q, from_location_id=place.pk, pool_id=pool.pk, grade_id=line.grade_id) for place, q, _c in chunks],
    )  # fmt: skip
    transfer = core.approve(org_services.system_actor(), organization, transfer.pk)
    if transfer.state != TransferState.APPROVED:
        raise UnprocessableError(
            "Core transfer approval is on; BR orders need it off.",
            message_bn="কোর স্থানান্তর অনুমোদন চালু আছে।",
            code="core_approval_on",
        )
    carrier = _carrier(organization, data.get("carrier"), required=False, offices=(source, dest))
    info = TransferOrderInfo.objects.create(
        organization=organization, transfer=transfer, request_line=line, source=source, destination=dest, item=item, pool=pool,
        grade=line.grade, qty=qty, stage=TransferStage.ORDERED, ordered_by=actor, ordered_by_role=_poster(actor, organization),
        resolver_office=resolver, order_text_bn=text, carrier=carrier,
        inspection_required=bool(data.get("inspection")) or policy.inspection_required(dest, value),
        created_by=actor, updated_by=actor,
    )  # fmt: skip
    line.qty_ordered += qty
    line.updated_by = actor
    line.save()
    _request_state(request)
    request.updated_by = actor
    request.save()
    _record(actor, "ordered", info, organization, source=source.key, qty=str(qty), resolver=resolver.key)
    emit("br.transfer.ordered", office=source, actor=actor, ref=("br_transfer.order", str(info.pk)),
         context={"extra_office_ids": [str(dest.pk)], **_words(info), "office": source.display_code})  # fmt: skip
    return info


def _carrier(
    organization: Organization, raw: Any, *, required: bool, offices: tuple[Office, ...] = ()
) -> Employee | None:
    if raw in (None, ""):
        if required:
            raise _invalid("carrier", "Name the person who carries it.", "কে বহন করবেন তা লিখুন।", "required")
        return None
    query = Employee.objects.filter(organization=organization, pk=_uuid(raw), is_active=True)
    if offices:  # only people of the two stores carry or check the goods
        query = query.filter(office__in=offices)
    found = query.first()
    if found is None:
        raise _invalid("carrier", "This person is not found.", "ব্যক্তিকে পাওয়া যায়নি।", "carrier")
    return found


def _info(organization: Organization, pk: uuid.UUID, *, lock: bool = False) -> TransferOrderInfo:
    query = TransferOrderInfo.objects.filter(organization=organization, pk=pk)
    if lock:
        query = query.select_for_update(of=("self",))
    found = query.select_related("transfer", "source", "destination", "item__base_uom", "carrier").first()
    if found is None:
        raise NotFoundError()
    return found


def _in_reach(actor: User, organization: Organization, office: Office, perm: str) -> None:
    if not org_selectors.office_qs(actor, organization, perm).filter(pk=office.pk).exists():
        raise NotFoundError()


# ---------------------------------------------------------------- cancel
@transaction.atomic
def cancel(actor: User, organization: Organization, pk: uuid.UUID) -> TransferOrderInfo:
    """Before it leaves the source: the hold is given back and the request line gets its quantity back."""
    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.destination, ORDER_PERM)
    if info.stage not in (TransferStage.ORDERED, TransferStage.WAITING_DISPATCH):
        raise InvalidState()
    if info.stage == TransferStage.WAITING_DISPATCH:
        engine.withdraw(actor, organization, DISPATCH_TYPE, info.pk)
    core.cancel(org_services.system_actor(), organization, info.transfer_id)
    _closed(actor, info, TransferStage.CANCELLED)
    _record(actor, "cancelled", info, organization)
    return info


def _closed(actor: User, info: TransferOrderInfo, stage: str) -> None:
    info.stage, info.updated_by = stage, actor
    info.save()
    if stage == TransferStage.CANCELLED and info.request_line_id:
        line = TransferRequestLine.objects.select_for_update().select_related("request").get(pk=info.request_line_id)
        line.qty_ordered = max(line.qty_ordered - info.qty, ZERO)
        line.save()
        _request_state(line.request)
        line.request.save()


# ---------------------------------------------------------------- dispatch
def dispatch_needs_incharge(actor: User, organization: Organization, source: Office) -> bool:
    return policy.incharge_required(source, "transfer_dispatch") and not _is_incharge(actor, organization, source)


@transaction.atomic
def dispatch(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> TransferOrderInfo:
    """The source store sends it. A carrier is required. With the In-Charge switch on, the Store In-Charge releases it
    first (unless the sender is the In-Charge)."""
    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.source, DISPATCH_PERM)
    if info.stage != TransferStage.ORDERED:
        raise InvalidState()
    info.carrier = _carrier(
        organization, data.get("carrier") or info.carrier_id, required=True, offices=(info.source, info.destination)
    )
    info.updated_by = actor
    if dispatch_needs_incharge(actor, organization, info.source):
        info.stage = TransferStage.WAITING_DISPATCH
        info.save()
        chains.ensure_workflow(actor, organization, DISPATCH_TYPE, info.source, [policy.INCHARGE], "স্থানান্তর প্রেরণ")
        instance = engine.submit(actor, organization, DISPATCH_TYPE, info.pk)
        if instance.status == InstanceStatus.PENDING:
            emit("br.transfer.dispatch_waiting", office=info.source, actor=actor, ref=("br_transfer.order", str(info.pk)),
                 context={**_words(info), "approver_user_ids": [str(u) for u in instance.waiting_on], "office": info.source.display_code})  # fmt: skip
        return info
    return _send(actor, organization, info)


def _send(actor: Any, organization: Organization, info: TransferOrderInfo) -> TransferOrderInfo:
    challan = engine_challan(organization, info.source)
    if settings_selectors.get("br.gatepass.on_dispatch", org=organization):
        info.gate_pass_no = settings_services.next_number(
            organization,
            GATEPASS_SERIES,
            timezone.localdate(),
            default_prefix="GP",
            warehouse_id=info.source.warehouse_id,
        )
    StockTransfer.objects.filter(pk=info.transfer_id).update(reference_no=challan)
    core.dispatch(org_services.system_actor(), organization, info.transfer_id, f"br-transfer-dispatch-{info.pk.hex}")
    info.challan_no, info.stage, info.dispatched_at, info.updated_by = (
        challan,
        TransferStage.IN_TRANSIT,
        timezone.now(),
        actor,
    )
    info.save()
    _record(actor, "dispatched", info, organization, challan_no=challan, gate_pass_no=info.gate_pass_no)
    emit("br.transfer.dispatched", office=info.source, actor=actor, ref=("br_transfer.order", str(info.pk)),
         context={"extra_office_ids": [str(info.destination_id)], **_words(info), "office": info.source.display_code})  # fmt: skip
    return info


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
    accepted = info.qty
    if result == InspectionResult.REJECTED:
        accepted = ZERO
    elif result == InspectionResult.PARTIAL:
        try:
            accepted = _quantity(
                info.item, data.get("accepted_qty"), set(masterdata_selectors.ft_in_unit_codes(organization))
            )
        except ValueError:
            raise _invalid("accepted_qty", "Enter the accepted quantity.", "গৃহীত পরিমাণ লিখুন।", "qty") from None
        if accepted >= info.qty:
            raise _invalid(
                "accepted_qty", "Partly accepted is less than was sent.", "আংশিক গ্রহণ পাঠানোর চেয়ে কম।", "qty"
            )
    inspection.result, inspection.report_bn, inspection.accepted_qty = result, text, accepted
    inspection.status, inspection.updated_by, inspection.reported_by = InspectionStatus.SUBMITTED, actor, actor
    inspection.save()
    _record(actor, "inspection_reported", info, organization, result=result, accepted=str(accepted))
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
    return any(p.post.upper() in posts for p in org_selectors.user_profiles(actor, organization))


def report_approvers(organization: Organization, info: TransferOrderInfo) -> list[uuid.UUID]:
    """The holders of the approver posts in the nearest office above the receiving store that has any."""
    ctx, office = SimpleNamespace(organization=organization), info.destination.parent
    while office is not None:
        if found := org_approvals.holders(ctx, office, _approver_posts(organization)):  # type: ignore[arg-type]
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
def _is_zero(raw: Any) -> bool:
    try:
        return Decimal(str(raw).strip()) == 0
    except InvalidOperation:
        return False


@transaction.atomic
def receive(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> TransferOrderInfo:
    """`{qty_received, shortage_reason}`. With inspection required the approved report comes first and caps the
    quantity. A shortage (sent less received) needs a reason and goes up the damage chain at the source store."""
    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.destination, RECEIVE_PERM)
    if info.stage not in (TransferStage.IN_TRANSIT, TransferStage.INSPECTION):
        raise InvalidState()
    cap = info.qty
    if info.inspection_required:
        inspection = TransferInspection.objects.filter(order=info).first()
        if inspection is None or inspection.status != InspectionStatus.APPROVED:
            raise UnprocessableError("The inspection report is not approved yet.", message_bn="পরিদর্শন প্রতিবেদন এখনও অনুমোদিত নয়।", code="inspection_pending",
                                     details=[{"field": "stage", "code": "inspection_pending", "message": "Inspection pending"}])  # fmt: skip
        cap = inspection.accepted_qty if inspection.accepted_qty is not None else info.qty
    raw = data.get("qty_received")
    try:
        got = (
            ZERO
            if _is_zero(raw)
            else _quantity(info.item, raw, set(masterdata_selectors.ft_in_unit_codes(organization)))
        )
    except ValueError:
        raise _invalid(
            "qty_received", "Enter the quantity that arrived.", "যা পৌঁছেছে তার পরিমাণ লিখুন।", "qty"
        ) from None
    if got > cap:
        raise UnprocessableError(f"At most {cap:f} can be received.", message_bn=f"সর্বোচ্চ {cap:f} গ্রহণ করা যায়।", code="over_received",
                                 details=[{"field": "qty_received", "code": "over_received", "message": f"At most {cap:f}"}])  # fmt: skip
    refused = info.qty - cap  # refused at inspection: goes back to the source store, not a shortage
    shortage = cap - got
    reason = str(data.get("shortage_reason", "")).strip()
    if shortage > 0 and not reason:
        raise _invalid(
            "shortage_reason", "Say why some of it did not arrive.", "কিছু মাল কেন পৌঁছায়নি তা লিখুন।", "required"
        )
    if got > 0:
        parts, left = [], got
        for line in info.transfer.lines.order_by("line_no"):
            take = min(line.base_qty, left)
            if take > 0:
                parts.append(core.Part(line.pk, take))
                left -= take
        core.receive(
            org_services.system_actor(), organization, info.transfer_id, parts, f"br-transfer-receive-{info.pk.hex}"
        )
    if refused > 0:  # core returns it to where it left from
        back, left, taken = [], refused, got
        for line in info.transfer.lines.order_by("line_no"):
            used = min(line.base_qty, taken)  # what the receipt above took from this line
            taken -= used
            take = min(line.base_qty - used, left)
            if take > 0:
                back.append(core.Part(line.pk, take))
                left -= take
        core.resolve_discrepancy(
            org_services.system_actor(), organization, info.transfer_id, core.RETURN, back,
            f"br-transfer-return-{info.pk.hex}", reason_code="", remarks=f"পরিদর্শনে প্রত্যাখ্যাত {info.challan_no}",
        )  # fmt: skip
        info.qty_returned = refused
        _record(actor, "returned_to_source", info, organization, qty=str(refused))
    info.qty_received, info.shortage_qty, info.shortage_reason = got, shortage, reason[:300]
    info.received_at, info.updated_by = timezone.now(), actor
    info.stage = (
        TransferStage.SHORTAGE
        if shortage > 0
        else (TransferStage.RETURNED if got == 0 and refused > 0 else TransferStage.RECEIVED)
    )
    info.save()
    _record(actor, "received", info, organization, qty=str(got), shortage=str(shortage))
    asked = info.request_line.request.created_by_id if info.request_line else None
    requester = str(asked) if asked else None
    context = {"extra_office_ids": [str(info.source_id)], **_words(info), "office": info.destination.display_code,
               "requester_user_id": requester, "subject_user_id": str(info.ordered_by_id)}  # fmt: skip
    emit(
        "br.transfer.received",
        office=info.destination,
        actor=actor,
        ref=("br_transfer.order", str(info.pk)),
        context=context,
    )
    if got > 0 and info.request_line:
        store_requisitions.tell_stock_arrived(
            organization, info.destination, info.request_line.request.requisition_ref, actor
        )
    if shortage > 0:
        _propose_shortage(actor, organization, info)
    return info


@transaction.atomic
def resubmit_shortage(actor: User, organization: Organization, pk: uuid.UUID, reason: str) -> TransferOrderInfo:
    """D-BR-052: after the source store refused the write-off, the receiving store may send it up again with a new
    reason. 409 unless the order is still in SHORTAGE and no request is waiting."""
    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.destination, RECEIVE_PERM)
    if info.stage != TransferStage.SHORTAGE:
        raise InvalidState()
    if ApprovalInstance.objects.filter(
        organization=organization, document_id=info.pk, document_type=SHORTAGE_TYPE, status=InstanceStatus.PENDING
    ).exists():
        raise InvalidState()
    reason = reason.strip()
    if not reason:
        raise _invalid("shortage_reason", "Give the reason again.", "কারণ আবার লিখুন।", "required")
    info.shortage_reason, info.note, info.updated_by = reason[:300], "", actor
    info.save()
    _record(actor, "shortage_resubmitted", info, organization, reason=reason[:300])
    _propose_shortage(actor, organization, info)
    return info


def _propose_shortage(actor: User, organization: Organization, info: TransferOrderInfo) -> None:
    chain = policy.chain_for("damage", info.source)
    chains.ensure_workflow(actor, organization, SHORTAGE_TYPE, info.source, chain, "স্থানান্তরে ঘাটতি")
    instance = engine.start(
        actor, organization, SHORTAGE_TYPE, info.pk
    )  # the receiver is outside the source store's reach, so no `submit`
    _record(actor, "shortage_proposed", info, organization, qty=str(info.shortage_qty))
    emit("br.transfer.shortage", office=info.source, actor=actor, ref=("br_transfer.order", str(info.pk)),
         context={"extra_office_ids": [str(info.destination_id)], **_words(info), "office": info.source.display_code, "subject_user_id": str(info.ordered_by_id),
                  "approver_user_ids": [str(u) for u in instance.waiting_on] if instance.status == InstanceStatus.PENDING else []})  # fmt: skip


# ---------------------------------------------------------------- approval wiring
def _dispatch_approved(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    info = _info(organization, pk, lock=True)
    if info.stage == TransferStage.WAITING_DISPATCH:
        _send(actor, organization, info)


def _dispatch_closed(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    """Not released: the transfer is ordered again, the In-Charge's words kept."""
    info = _info(organization, pk, lock=True)
    if info.stage == TransferStage.WAITING_DISPATCH:
        info.stage, info.note, info.updated_by = TransferStage.ORDERED, comment[:500], actor
        info.save()
        _record(actor, "dispatch_refused", info, organization, comment=comment)


def _shortage_approved(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    """The write-off is posted in core as the BR system actor (D-BR-037); the approver is named in BR's own audit."""
    info = _info(organization, pk, lock=True)
    if info.stage != TransferStage.SHORTAGE:
        return
    core.resolve_discrepancy(
        org_services.system_actor(), organization, info.transfer_id, core.WRITE_OFF, [], f"br-transfer-writeoff-{info.pk.hex}",
        reason_code="", remarks=f"ঘাটতি {info.challan_no}: {info.shortage_reason}",
    )  # fmt: skip
    _closed(actor, info, TransferStage.CLOSED)
    _record(actor, "shortage_written_off", info, organization, qty=str(info.shortage_qty), approver=str(actor.pk))


def _shortage_refused(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    info = _info(organization, pk, lock=True)
    if info.stage == TransferStage.SHORTAGE:
        info.note, info.updated_by = f"write-off refused: {comment}"[:500], actor
        info.save()
        _record(actor, "shortage_refused", info, organization, comment=comment)


def _load_for(open_stage: str, title: str, *, use_destination: bool = False) -> Any:
    def load(organization: Organization, pk: uuid.UUID) -> workflow_registry.DocumentInfo | None:
        info = (
            TransferOrderInfo.objects.filter(organization=organization, pk=pk)
            .select_for_update(of=("self",))
            .select_related("transfer", "source", "destination")
            .first()
        )
        if info is None:
            return None
        return workflow_registry.DocumentInfo(
            number=info.challan_no, title=f"{title} {info.source.display_code}→{info.destination.display_code}",
            version=info.transfer.version, open_for_approval=info.stage == open_stage,
            warehouse_id=info.source.warehouse_id,  # type: ignore[arg-type]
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


def register() -> None:
    from core.files import owners

    owners.register(
        REPORT_OWNER, _report_owner, view_permission=None, manage_permission=INSPECT_PERM, is_open=_report_is_open
    )
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=DISPATCH_TYPE, name_en="Transfer dispatch: Store In-Charge", name_bn="স্থানান্তর প্রেরণ: স্টোর ইনচার্জ",
            approve_permission=INCHARGE_APPROVE, submit_permission=DISPATCH_PERM, load=_load_for(TransferStage.WAITING_DISPATCH, "Dispatch"),
            on_approved=_dispatch_approved, on_rejected=_dispatch_closed, on_returned=_dispatch_closed,
            link=lambda pk: f"/br/transfer/{pk}", announces_outcome=False,
        )
    )  # fmt: skip
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=SHORTAGE_TYPE, name_en="Transfer shortage write-off", name_bn="স্থানান্তরে ঘাটতি বাতিল",
            approve_permission=DAMAGE_APPROVE, submit_permission=RECEIVE_PERM, load=_load_for(TransferStage.SHORTAGE, "Shortage"),
            on_approved=_shortage_approved, on_rejected=_shortage_refused, on_returned=_shortage_refused,
            link=lambda pk: f"/br/transfer/{pk}", announces_outcome=False,
        )
    )  # fmt: skip
