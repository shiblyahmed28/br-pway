"""br_store: what the phone app of a requester reads (9.2). Small answers, only the person's own store, and how much is
in stock as a word (in stock, low, out) unless `br.mobile.show_qty` is on."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, cast

from django.db.models import Q, QuerySet

from apps.br_items import selectors as item_selectors
from apps.br_items.models import ItemOfficeSetting
from apps.br_org import selectors as org_selectors
from apps.br_org.models import Employee, Office
from apps.inventory import selectors as inventory_selectors
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Category, Item, Tracking
from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from . import selectors_req
from .models import BrReqInfo, BrReqIssue, BrReturnRequest, ReturnRequestState
from .services_out import SIDES

CREATE = "workflow.requisition.create"
PAGE = 30
ZERO = Decimal(0)


def show_qty(organization: Organization) -> bool:
    return bool(settings_selectors.get("br.mobile.show_qty", org=organization))


def person_of(user: User, organization: Organization) -> Employee | None:
    return (
        Employee.objects.filter(organization=organization, user=user, is_active=True)
        .select_related("designation", "office", "gang__section")
        .first()
    )


def my_store(user: User, organization: Organization, key: str = "") -> Office:
    """The store a person asks from: the one named, when their role reaches it; else their own; else the first."""
    stores = org_selectors.office_qs(user, organization, CREATE).filter(warehouse__isnull=False)
    if key:
        found = stores.filter(key=key).first()
    else:
        person = person_of(user, organization)
        found = (stores.filter(pk=person.office_id).first() if person else None) or stores.order_by("key").first()
    if found is None:
        raise NotFoundError()
    return cast(Office, found)


def own(user: User, organization: Organization) -> QuerySet[BrReqInfo]:
    """The requisitions that are the person's own: written by them, for them, or to be collected by them."""
    return selectors_req.own(user, organization)


def home(user: User, organization: Organization) -> dict[str, Any]:
    office = my_store(user, organization)
    person = person_of(user, organization)
    gang = person.gang if person else None
    mine = own(user, organization)
    waiting = BrReqIssue.objects.filter(
        requisition__in=mine.values("requisition"), ready_at__isnull=False, collected_at__isnull=True,
        issue__reversed_at__isnull=True,
    ).values("requisition")  # fmt: skip
    ready = list(mine.filter(requisition__in=waiting).order_by("-requisition__created_at")[:5])
    return {
        "person": (
            {
                "name_bn": person.name_bn, "name_en": person.name_en,
                "designation_bn": person.designation.name_bn, "designation_en": person.designation.name_en,
            }
            if person
            else None
        ),
        "office": {"key": office.key, "name_bn": office.name_bn, "name_en": office.name_en, "phone": office.phone},
        "gang": (
            {
                "number": gang.number, "section_bn": gang.section.name_bn, "section_en": gang.section.name_en,
                "km_from": gang.km_from, "km_to": gang.km_to,
                "mates": gang.mate_count, "keymen": gang.keyman_count, "waymen": gang.wayman_count,
            }
            if gang
            else None
        ),
        "ready": selectors_req.rows(ready),
        "active": mine.filter(selectors_req.TABS["active"]).count(),
    }  # fmt: skip


def groups(organization: Organization, office: Office) -> list[dict[str, str]]:
    """The item groups (top categories) that hold something this store may hand out."""
    paths = _items(organization, office).values_list("category__path", flat=True).distinct()
    roots = {p.strip("/").split("/")[0] for p in paths if p}
    found = Category.objects.filter(organization=organization, pk__in=roots).order_by("name_en")
    return [{"code": c.code, "name_bn": c.name_bn or c.name_en, "name_en": c.name_en} for c in found]


def _items(organization: Organization, office: Office) -> QuerySet[Item]:
    off = ItemOfficeSetting.objects.filter(office=office, is_enabled=False).values("item_id")
    return Item.objects.filter(organization=organization, is_active=True, tracking_mode=Tracking.BULK).exclude(
        pk__in=off
    )


def items(organization: Organization, office: Office, q: str = "", group: str = "", page: int = 1) -> dict[str, Any]:
    """A page of items a requester may ask for. `level` is IN, LOW (below the reorder level) or OUT."""
    rows = _items(organization, office).select_related("base_uom", "category")
    if text := q.strip():
        rows = rows.filter(selectors_req.item_match(organization, text))
    if group:
        root = Category.objects.filter(organization=organization, code=group, parent__isnull=True).first()
        rows = rows.filter(category__path__startswith=root.path) if root else rows.none()
    start = (page - 1) * PAGE
    free: dict[uuid.UUID, dict[uuid.UUID, Decimal]] = {}
    warehouse_id = cast(Any, office.warehouse_id)
    # only what a requisition could be served from (the same count as its detail): not the dispatch or receiving bay
    in_stock = {
        b.item_id
        for b in inventory_selectors.free_stock(organization, warehouse_id, list(rows.values_list("pk", flat=True)))
    }
    # what the store has comes first: a phone shows only a few rows
    ordered = rows.annotate(_has=Q(pk__in=in_stock)).order_by("-_has", "name_en", "code")
    found = list(ordered[start : start + PAGE + 1])
    more, found = len(found) > PAGE, found[:PAGE]
    for balance in inventory_selectors.free_stock(organization, warehouse_id, [i.pk for i in found]):
        pools = free.setdefault(balance.item_id, {})
        pools[balance.pool_id] = pools.get(balance.pool_id, ZERO) + balance.qty
    level_of = item_selectors.level_lookup({i.pk for i in found})
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    with_qty = show_qty(organization)
    out = []
    for item in found:
        pools = free.get(item.pk, {})
        total = sum(pools.values(), ZERO)
        low = any(
            qty > 0 and (level := level_of(item.pk, pool, office.pk)) is not None and qty < level
            for pool, qty in pools.items()
        )
        out.append(
            {
                "id": str(item.pk), "code": item.code, "name_bn": item.name_bn, "name_en": item.name_en,
                "uom": item.base_uom.code, "ft_in": item.base_uom.code in ft_in,
                "group": item.category.path.strip("/").split("/")[0] if item.category else "",
                "level": "OUT" if total <= 0 else "LOW" if low else "IN", "qty": total if with_qty else None,
            }
        )  # fmt: skip
    return {"results": out, "more": more, "page": page}


def form(user: User, organization: Organization, office: Office) -> dict[str, Any]:
    """What the "for what work" step offers: the types of work, the sides of the line, and who may collect (the
    people of the person's own gang, else of the store) without their numbers."""
    from .models import WorkType

    person = person_of(user, organization)
    gang = person.gang if person and person.office_id == office.pk else None
    people = Employee.objects.filter(organization=organization, office=office, is_active=True)
    people = people.filter(gang=gang) if gang else people
    listed = list(people.select_related("designation").order_by("name_en")[:100])
    if person is not None and person.office_id == office.pk and all(e.pk != person.pk for e in listed):
        listed.insert(0, person)  # a long register never hides the person themselves
    types = WorkType.objects.filter(organization=organization, is_active=True)
    return {
        "office": office.key,
        "gang": str(gang.pk) if gang else "",
        "me": str(person.pk) if person else "",
        "work_types": [
            {"id": str(w.pk), "name_bn": w.name_bn, "name_en": w.name_en} for w in types
        ],
        "line_sides": list(SIDES),
        "collectors": [
            {
                "id": str(e.pk), "name_bn": e.name_bn, "name_en": e.name_en,
                "designation_bn": e.designation.name_bn, "designation_en": e.designation.name_en,
                "reachable": bool(e.mobile or e.email),
            }
            for e in listed
        ],
        "groups": groups(organization, office),
    }  # fmt: skip


def returnable(user: User, organization: Organization) -> list[dict[str, Any]]:
    """The person's collected lines of which something may still come back, newest first."""
    from . import services_return_request

    mine = own(user, organization)
    collected = BrReqIssue.objects.filter(
        requisition__in=mine.values("requisition"), collected_at__isnull=False, issue__reversed_at__isnull=True
    ).values("requisition")
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    out = []
    found = list(
        mine.filter(requisition__in=collected)
        .prefetch_related("requisition__lines__item__base_uom")
        .order_by("-requisition__created_at")[:50]
    )
    ids = [x.requisition_id for x in found]
    had, back = services_return_request.collected_qty(ids), services_return_request.gone_back(ids)
    for info in found:
        for line in info.requisition.lines.all():
            room = had.get(str(line.pk), ZERO) - back.get(line.pk, ZERO)
            if room > 0:
                out.append(
                    {
                        "requisition": str(info.requisition_id), "number": info.requisition.number,
                        "line_no": line.line_no, "item_name_bn": line.item.name_bn, "item_name_en": line.item.name_en,
                        "uom": line.item.base_uom.code, "ft_in": line.item.base_uom.code in ft_in,
                        "issued": had.get(str(line.pk), 0), "can_return": room,
                    }
                )  # fmt: skip
    return out


def return_requests(user: User, organization: Organization, state: str = "") -> QuerySet[BrReturnRequest]:
    """The return requests of the stores where the person takes items in."""
    from .services_req import RECEIVE

    offices = org_selectors.office_qs(user, organization, RECEIVE).values("pk")
    seen = selectors_req.requisitions(user, organization).values("requisition")
    rows = BrReturnRequest.objects.filter(
        organization=organization, requisition__in=seen, requisition__br_req__office__in=offices
    ).select_related("requisition", "line__item__base_uom", "created_by")
    return rows.filter(state=state) if state in ReturnRequestState.values else rows


def return_request_row(row: BrReturnRequest) -> dict[str, Any]:
    item = row.line.item
    return {
        "id": str(row.pk), "requisition": str(row.requisition_id), "number": row.requisition.number,
        "line_no": row.line.line_no, "item_name_bn": item.name_bn, "item_name_en": item.name_en,
        "uom": item.base_uom.code, "qty": row.qty, "reason": row.reason, "state": row.state, "comment": row.comment,
        "at": row.created_at,
    }  # fmt: skip
