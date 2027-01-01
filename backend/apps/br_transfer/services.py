# ruff: noqa: E501
"""br_transfer: store-to-store transfer (docs/modules/br_transfer.md): the finder, the request and the order.

Request (the store lacks items) -> order (the officer over both stores, `services_who`, picks a store with spare stock;
core writes and holds the transfer) -> the code of the sending SSAE lets it go (`services_send`) -> on the way ->
inspection where it is on, and the count on arrival (`services_arrival`). Every stock change is a core transfer step;
BR writes no ledger rows."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import F, Q, Sum
from django.utils import timezone

from apps.br_comms.notify.services import emit
from apps.br_items import selectors as item_selectors
from apps.br_org import holders
from apps.br_org import selectors as org_selectors
from apps.br_org import services as org_services
from apps.br_org.approvals import ancestor
from apps.br_org.models import Employee, Office, OfficeStatus
from apps.br_store import policy, selectors_memo, services_memo
from apps.br_store.models import MemoKind
from apps.br_store.services_limits import lock_store
from apps.br_store.services_out import Line, _allocate, _invalid, _quantity, _uuid
from apps.inventory.models import InventoryBalance, StockGrade, StockPool, TransferState
from apps.inventory.services import transfers as core
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Item, Tracking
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
    RequestStatus,
    TransferOrderInfo,
    TransferOrderLine,
    TransferRequest,
    TransferRequestLine,
    TransferStage,
)
from .services_who import Orderer, post_held, posts_of, printed_name, who_orders

REQUEST_PERM, ORDER_PERM = "br.transfer.request", "br.transfer.order"
DISPATCH_PERM, RECEIVE_PERM, INSPECT_PERM = "br.transfer.dispatch", "br.transfer.receive", "br.transfer.inspect"
INSPECT_APPROVE_PERM = "br.transfer.inspect_approve"
REPORT_OWNER = "br_transfer.inspection"  # core files: photos and papers of an inspection report
APPROVER_POSTS_SETTING = "br.transfer.inspect_approver_posts"
DAMAGE_APPROVE, INCHARGE_APPROVE = "br.damage.approve", "br.store.approve"
DISPATCH_TYPE, SHORTAGE_TYPE = "br_transfer_dispatch", "br_transfer_shortage"
REQUEST_SERIES = "br.transfer_request"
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


def _words(info: TransferOrderInfo, lines: list[TransferOrderLine] | None = None) -> dict[str, str]:
    """What every message about an order may say, in both languages: the first item, and how many more there are."""
    lines = lines_of(info) if lines is None else lines
    first, more = lines[0], len(lines) - 1
    return {
        "challan_no": info.challan_no, "qty": f"{first.qty.normalize():f}", "uom": first.item.base_uom.code,
        **item_selectors.unit_words(first.item.base_uom),
        "source_name_bn": info.source.name_bn, "source_name_en": info.source.name_en or info.source.name_bn,
        "destination_name_bn": info.destination.name_bn, "destination_name_en": info.destination.name_en or info.destination.name_bn,
        "item_name_bn": first.item.name_bn + (f" (আরও {_bn(str(more))}টি আইটেম)" if more else ""),
        "item_name_en": (first.item.name_en or first.item.name_bn) + (f" (and {more} more)" if more else ""),
    }  # fmt: skip


def lines_of(info: TransferOrderInfo) -> list[TransferOrderLine]:
    return list(info.lines.select_related("item__base_uom", "pool", "grade").order_by("line_no"))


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
    from `for_office`). A store outside the reach is never listed. `orders` names the office and the posts that order from
    this store, and `may_order` says whether that is the caller."""
    offices = [
        o
        for o in org_selectors.office_qs(actor, organization, ORDER_PERM)
        .filter(warehouse__isnull=False, status=OfficeStatus.LIVE)
        .select_related("level", "parent__level", "parent__parent__level", "parent__parent__parent__level")
        if for_office is None or o.pk != for_office.pk
    ]
    if not offices:
        return []
    away = distances(organization, for_office, offices) if for_office else {}
    found = []
    for row in _spare_rows(organization, offices, item, grade, pool):
        office = row["office"]
        orderer = who_orders(office, for_office) if for_office else None
        found.append({
            "office": office.key, "office_name_bn": office.name_bn, "office_name_en": office.name_en, "pool": row["pool"],
            "free": row["free"], "reorder": row["reorder"], "spare": row["spare"], "covers": row["spare"] >= qty,
            "distance_km": away.get(office.pk), "may_order": bool(post_held(actor, orderer)),
            "orders": {"name_bn": orderer.office.name_bn, "name_en": orderer.office.name_en, "posts": list(orderer.posts)} if orderer else None,
        })  # fmt: skip
    return sorted(found, key=lambda r: (-r["spare"], r["distance_km"] is None, r["distance_km"] or 0, r["office"]))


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


def _officer_above(actor: User, office: Office) -> Office | None:
    """The lowest office above this store at which the person holds, now, a post that orders transfers."""
    for level in ("SUBDIV", "DIV", "ZONE"):
        above = ancestor(office, level)
        if above is not None and post_held(actor, Orderer(above, posts_of(above))):
            return above
    return None


def stores_to_ask_for(actor: User, organization: Organization) -> list[Office]:
    """The stores in whose name this person writes a request: the own ones, and those that are not live and have no
    users yet, by the officer above them (D-BR-136). A live store asks for itself."""
    stores = Office.objects.filter(level__is_store=True, warehouse__isnull=False).select_related("level", "parent")
    own = stores.filter(pk__in=org_selectors.office_qs(actor, organization, REQUEST_PERM).values("pk"))
    found = {o.pk: o for o in own.exclude(status=OfficeStatus.CLOSED)}
    waiting = stores.filter(
        pk__in=org_selectors.office_qs(actor, organization, ORDER_PERM).values("pk"),
        status__in=(OfficeStatus.PROPOSED, OfficeStatus.PREPARING),
    )
    found.update({o.pk: o for o in waiting if o.pk not in found and _officer_above(actor, o)})
    return sorted(found.values(), key=lambda o: o.key)


def store_to_ask_for(actor: User, organization: Organization, key: str) -> Office:
    office = next((o for o in stores_to_ask_for(actor, organization) if o.key == key), None)
    if office is None:
        raise NotFoundError()
    return office


@transaction.atomic
def create_request(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> TransferRequest:
    """The store (`office`) tells its AEN/SAEN what it lacks. Nothing moves yet. Written by a DEN or CE for a store that
    is not live, it waits for that officer."""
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
    writer = _officer_above(actor, office) if office.status != OfficeStatus.LIVE else None
    asked = writer or ancestor(office, "SUBDIV")
    request = TransferRequest.objects.create(
        passed_to=writer if writer is not None and writer.level.code != "SUBDIV" else None,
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
    approvers = [pk for pk in holders.holder_ids(asked, posts_of(asked)) if pk != actor.pk] if asked else []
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
    if request.orders.exclude(stage=TransferStage.CANCELLED).exists():
        raise InvalidState(
            "Some of this request is already ordered.", message_bn="এই অনুরোধের কিছু অংশ আদেশ হয়ে গেছে।"
        )
    request.status, request.note, request.updated_by = RequestStatus.REJECTED, reason.strip()[:500], actor
    request.save()
    _record(actor, "request_rejected", request, organization, reason=reason)
    return request


def asking_store(actor: User, organization: Organization, key: str) -> Office | None:
    """The store that needs the items: in the officer's reach, or the store of a request that was passed to them."""
    reach = org_selectors.office_qs(actor, organization, ORDER_PERM)
    passed = TransferRequest.objects.filter(organization=organization, passed_to__in=reach).values("office_id")
    return Office.objects.filter(
        Q(pk__in=reach.values("pk")) | Q(pk__in=passed), organization=organization, key=key
    ).first()


def _request_for_order(actor: User, organization: Organization, pk: uuid.UUID) -> TransferRequest:
    """The request, locked, when its store or the office it was passed to is in the caller's order reach (else 404)."""
    reach = org_selectors.office_qs(actor, organization, ORDER_PERM)
    request = (
        TransferRequest.objects.select_for_update(of=("self",))
        .filter(Q(office__in=reach) | Q(passed_to__in=reach), organization=organization, pk=pk)
        .select_related("office", "passed_to__level")
        .first()
    )
    if request is None:
        raise NotFoundError()
    return request


def next_office(request: TransferRequest) -> Office | None:
    """Who is asked next when the officers so far have no store to order from: the DEN, then the CE, then the CE of the
    other zone. None: everybody was asked."""
    now = request.passed_to or ancestor(request.office, "SUBDIV")
    if now is None:
        return ancestor(request.office, "DIV") or ancestor(request.office, "ZONE")
    if now.level.code != "ZONE":
        return ancestor(now.parent, "DIV" if now.level.code == "SUBDIV" else "ZONE")
    if now != ancestor(request.office, "ZONE"):
        return None
    others = Office.objects.filter(organization=request.organization, level__code="ZONE", status=OfficeStatus.LIVE)
    return others.exclude(pk=now.pk).order_by("key").first()


@transaction.atomic
def pass_on(actor: User, organization: Organization, pk: uuid.UUID) -> TransferRequest:
    """No spare stock here: the next office is asked as well. The officers so far still see the request."""
    request = _request_for_order(actor, organization, pk)
    if request.status not in (RequestStatus.OPEN, RequestStatus.PARTLY_ORDERED):
        raise InvalidState()
    now, target = request.passed_to or ancestor(request.office, "SUBDIV"), next_office(request)
    post = post_held(actor, Orderer(now, posts_of(now))) if now else ""
    if now is None or not post:
        raise PermissionDeniedError()  # only the officer it waits for now
    if target is None:
        raise InvalidState("Every office was asked already.", message_bn="সব দপ্তরকে আগেই জানানো হয়েছে।")
    request.passed_to, request.updated_by = target, actor
    request.passed_by = [*request.passed_by, printed_name(actor, now, post)]
    request.save()
    _record(actor, "request_passed_on", request, organization, office=target.key)
    emit("br.transfer.requested", office=request.office, actor=actor, ref=("br_transfer.request", str(request.pk)),
         context={"approver_user_ids": [str(u) for u in holders.holder_ids(target, posts_of(target))],
                  "office": request.office.display_code, "no": request.no})  # fmt: skip
    return request


# ---------------------------------------------------------------- order
def _bn(text: str) -> str:
    """A BR paper is in Bangla digits (rule 10), whoever wrote the wording."""
    return text.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def order_text_template(organization: Organization) -> str:
    """The wording set in master settings ({item} {qty} {uom} {source} {destination}), or empty for the built-in one."""
    return str(settings_selectors.get("br.transfer.order_text_bn", org=organization) or "").strip()


def _order_text(organization: Organization, dest: Office, source: Office, lines: list[Line]) -> str:
    """One item is named with its quantity; several are listed on the challan, so the sentence says how many."""
    first = lines[0]
    item = first.item.name_bn or first.item.name_en
    qty, uom = f"{first.qty.normalize():f}", item_selectors.unit_bn(first.item.base_uom)
    if len(lines) > 1:
        item, qty, uom = "তালিকার", str(len(lines)), "প্রকার মালামাল"
    values = {"item": item, "qty": qty, "uom": uom, "source": source.name_bn, "destination": dest.name_bn}
    if template := order_text_template(organization):
        try:
            return _bn(template.format(**values))
        except (KeyError, IndexError, ValueError):
            pass
    return _bn(
        f"{dest.name_bn} এর চাহিদা অনুযায়ী {item} {qty} {uom} "
        f"{source.name_bn} থেকে {dest.name_bn}-এ স্থানান্তরের আদেশ দেওয়া হলো।"
    )


def _order_lines(
    organization: Organization, request: TransferRequest, rows: Any
) -> tuple[list[Line], list[TransferRequestLine]]:
    """What the officer orders: lines of the request, none for more than is still needed."""
    if not isinstance(rows, list) or not 1 <= len(rows) <= 50:
        raise _invalid("lines", "An order has 1 to 50 lines.", "লাইন সংখ্যা ১ থেকে ৫০।", "out_of_range")
    asked = {
        x.pk: x
        for x in TransferRequestLine.objects.select_for_update(of=("self",))
        .filter(request=request)
        .select_related("item__base_uom", "grade", "pool")
    }
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    pools = {p.code: p for p in StockPool.objects.for_org(organization).filter(is_active=True)}
    lines: list[Line] = []
    found: list[TransferRequestLine] = []
    seen: set[Any] = set()
    for n, row in enumerate(rows, start=1):
        row = row if isinstance(row, dict) else {}
        line = asked.get(_uuid(row.get("request_line")))
        if line is None or line.pk in seen:
            raise _invalid(f"lines[{n}].request_line", "Choose a line of the request.", "অনুরোধের একটি লাইন বেছে নিন।", "request_line")  # fmt: skip
        try:
            qty = _quantity(line.item, row.get("qty"), ft_in)
        except ValueError:
            raise _invalid(
                f"lines[{n}].qty", "Enter a quantity above zero.", "শূন্যের বেশি পরিমাণ লিখুন।", "qty"
            ) from None
        left = line.qty_needed - line.qty_ordered
        if qty > left:
            said = f"{line.item.code}: only {left.normalize():f} is still needed."
            raise UnprocessableError(said, message_bn=f"{line.item.code}: আর মাত্র {_bn(f'{left.normalize():f}')} প্রয়োজন।", code="over_ordered",
                                     details=[{"field": f"lines[{n}].qty", "code": "over_ordered", "message": said}])  # fmt: skip
        pool = line.pool or pools.get(str(row.get("pool") or "").upper())
        if pool is None:
            raise _invalid(f"lines[{n}].pool", "Choose the stock category.", "স্টক ক্যাটাগরি বেছে নিন।", "pool")
        if (line.item_id, pool.pk, line.grade_id) in seen:
            raise _invalid(
                f"lines[{n}].pool", "This item is in the order twice.", "এই আইটেমটি আদেশে দুইবার আছে।", "twice"
            )
        seen.update((line.pk, (line.item_id, pool.pk, line.grade_id)))
        lines.append(Line(line.item, pool, line.grade, qty))
        found.append(line)
    return lines, found


def _check_spare(organization: Organization, source: Office, lines: list[Line]) -> None:
    for n, line in enumerate(lines, start=1):
        spare = next((r["spare"] for r in _spare_rows(organization, [source], line.item, line.grade, line.pool)), ZERO)
        if line.qty > spare:
            said = f"{source.display_code} has only {spare.normalize():f} of {line.item.code} to spare."
            raise UnprocessableError(
                said, message_bn=f"{source.display_code} এ {line.item.code} উদ্বৃত্ত আছে মাত্র {_bn(f'{spare.normalize():f}')}।", code="over_spare",
                details=[{"field": f"lines[{n}].qty", "code": "over_spare", "message": said}],
            )  # fmt: skip


@transaction.atomic
def order(actor: User, organization: Organization, request_id: uuid.UUID, data: dict[str, Any]) -> TransferOrderInfo:
    """`{source, lines: [{request_line, qty, pool?}], order_text?, carrier?, inspection?}`. Only the officer over both
    stores orders (`who_orders`). Core writes one transfer for all lines and holds the stock; the lock on the sending
    store is the one its stock outs take, so nothing is promised twice."""
    request = _request_for_order(actor, organization, request_id)
    dest = _store(organization, request.office)
    if request.status not in (RequestStatus.OPEN, RequestStatus.PARTLY_ORDERED):
        raise InvalidState()
    source = _store(
        organization,
        Office.objects.filter(organization=organization, key=str(data.get("source", "")), status=OfficeStatus.LIVE)
        .select_related("parent")
        .first(),
    )
    if source.pk == dest.pk:
        raise _invalid("source", "Choose another store.", "অন্য স্টোর বেছে নিন।", "same_office")
    orderer = who_orders(source, dest)
    post = post_held(actor, orderer)
    if orderer is None or not post:
        who = "/".join(orderer.posts) if orderer else "—"
        where_bn, where_en = (orderer.office.name_bn, orderer.office.name_en) if orderer else ("", "")
        raise PermissionDeniedError(
            f"Between these two stores the {who} of {where_en} orders. Pass the request on.",
            message_bn=f"এই দুই স্টোরের মধ্যে স্থানান্তরের আদেশ দেন {where_bn} এর {who}। অনুরোধটি তাঁকে পাঠান।",
        )
    order_id = services_memo.new_paper_id()
    memo = services_memo.give(  # before the stock rows are locked
        source, MemoKind.TRANSFER_ORDER, ("transfer", order_id), (dest.name_bn, dest.name_en), actor=actor
    )
    lock_store(source)
    lines, asked = _order_lines(organization, request, data.get("lines"))
    _check_spare(organization, source, lines)
    chunks = [(line, place, qty, cost) for line in lines for place, qty, cost in _allocate(organization, source, line)]
    value = sum((qty * cost for _line, _place, qty, cost in chunks), ZERO)
    text = str(data.get("order_text") or "").strip() or _order_text(organization, dest, source, lines)
    system = org_services.system_actor()
    transfer = core.create(
        system, organization, source.warehouse_id, dest.warehouse_id,  # type: ignore[arg-type]
        {"remarks": text[:1000]},
        [
            core.TransferLine(item_id=x.item.pk, qty=qty, from_location_id=place.pk, pool_id=x.pool.pk, grade_id=x.grade.pk)
            for x, place, qty, _cost in chunks
        ],
    )  # fmt: skip
    transfer = core.approve(system, organization, transfer.pk)
    if transfer.state != TransferState.APPROVED:
        raise UnprocessableError(
            "Core transfer approval is on; BR orders need it off.",
            message_bn="কোর স্থানান্তর অনুমোদন চালু আছে।",
            code="core_approval_on",
        )
    names = [*request.passed_by, printed_name(actor, orderer.office, post)]
    info = TransferOrderInfo.objects.create(
        id=order_id, order_no=memo.number, organization=organization, transfer=transfer, request=request, source=source, destination=dest,
        stage=TransferStage.ORDERED, ordered_by=actor, ordered_by_role=post, resolver_office=orderer.office,
        order_text_bn=text, officers_bn="; ".join(dict.fromkeys(names))[:500],
        carrier=_carrier(organization, data.get("carrier"), required=False, offices=(source, dest)),
        inspection_required=bool(data.get("inspection")) or policy.inspection_required(dest, value),
        created_by=actor, updated_by=actor,
    )  # fmt: skip
    TransferOrderLine.objects.bulk_create(
        TransferOrderLine(
            organization=organization, order=info, line_no=n, request_line=wanted, item=line.item, pool=line.pool,
            grade=line.grade, qty=line.qty, created_by=actor, updated_by=actor,
        )
        for n, (line, wanted) in enumerate(zip(lines, asked, strict=True), start=1)
    )  # fmt: skip
    for line, wanted in zip(lines, asked, strict=True):
        wanted.qty_ordered += line.qty
        wanted.updated_by = actor
        wanted.save()
    _request_state(request)
    request.updated_by = actor
    request.save()
    _record(
        actor, "ordered", info, organization, source=source.key, resolver=orderer.office.key,
        lines=[{"item": x.item.code, "qty": str(x.qty)} for x in lines],
    )  # fmt: skip
    emit("br.transfer.ordered", office=source, actor=actor, ref=("br_transfer.order", str(info.pk)),
         context={"extra_office_ids": [str(dest.pk)], **_words(info), "office": source.display_code,
                  "subject_user_id": str(info.ordered_by_id)})  # fmt: skip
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
    found = query.select_related("transfer", "source", "destination", "request", "carrier").first()
    if found is None:
        raise NotFoundError()
    return found


def _in_reach(actor: User, organization: Organization, office: Office, perm: str) -> None:
    if not org_selectors.office_qs(actor, organization, perm).filter(pk=office.pk).exists():
        raise NotFoundError()


# ---------------------------------------------------------------- cancel
@transaction.atomic
def cancel(actor: User, organization: Organization, pk: uuid.UUID) -> TransferOrderInfo:
    """Before it leaves the source: the hold is given back and the request gets its quantities back. By the officers over
    both stores."""
    info = _info(organization, pk, lock=True)
    if not post_held(actor, who_orders(info.source, info.destination)):
        _in_reach(actor, organization, info.destination, ORDER_PERM)
        raise PermissionDeniedError()
    if info.stage not in (TransferStage.ORDERED, TransferStage.READY, TransferStage.WAITING_DISPATCH):
        raise InvalidState()
    engine.withdraw(actor, organization, DISPATCH_TYPE, info.pk)  # of an order prepared before 13.6
    core.cancel(org_services.system_actor(), organization, info.transfer_id)
    info.stage, info.updated_by = TransferStage.CANCELLED, actor
    info.save()
    services_memo.cancel(actor, "transfer", info.pk, selectors_memo.ORDER_CANCELLED)
    for line in info.lines.exclude(request_line=None):
        assert line.request_line_id is not None
        wanted = TransferRequestLine.objects.select_for_update().get(pk=line.request_line_id)
        wanted.qty_ordered = max(wanted.qty_ordered - line.qty, ZERO)
        wanted.save()
    if info.request is not None:
        _request_state(info.request)
        info.request.save()
    _record(actor, "cancelled", info, organization)
    return info
