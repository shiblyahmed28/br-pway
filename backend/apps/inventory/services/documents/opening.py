"""Opening stock (6.1, D-063). The posted OPENING transaction is the document: one per warehouse.

An item's opening is posted once per warehouse, unless `inventory.allow_additional_opening` is on; a reversed
opening no longer counts. A lock per warehouse, held until commit, makes two concurrent openings run one after the
other, so only one passes that check."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db import connection, transaction

from apps.masterdata.models import Item
from apps.warehouses import selectors as warehouse_selectors
from core.accounts.models import User
from core.common.exceptions import NotFoundError, PermissionDeniedError, UnprocessableError, ValidationFailed
from core.organizations.models import Organization
from core.rbac.selectors import effective_scope
from core.settings_registry import selectors as settings_selectors

from ... import selectors
from ...models import InventoryLot, TransactionType
from .. import units
from ..posting import PostingLine, PostingRequest, PostingResult, post_transaction

PERMISSION = "inventory.opening.post"
ALLOW_ADDITIONAL_SETTING = "inventory.allow_additional_opening"
STATUS = "AVAILABLE"


@dataclass(frozen=True)
class OpeningLine:
    item_id: uuid.UUID
    qty: Decimal
    location_id: uuid.UUID
    uom_id: uuid.UUID | None = None  # None: the item's base unit
    unit_cost: Decimal | None = None  # per entered unit
    lot_id: uuid.UUID | None = None
    lot_no: str = ""  # instead of `lot_id`: the item's lot with this number, made if it has none
    mfg_date: date | None = None
    expiry_date: date | None = None
    serial_no: str = ""
    remarks: str = ""


def _invalid(field: str, en: str, bn: str, code: str) -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def check_may_post(actor: User, organization: Organization, warehouse_id: uuid.UUID) -> None:
    """403 without the permission; a warehouse outside its scope, or of another organization, is 404."""
    scope = effective_scope(actor, organization, PERMISSION)
    if not scope.granted:
        raise PermissionDeniedError()
    if not warehouse_selectors.warehouses_in_scope(organization, scope).filter(pk=warehouse_id).exists():
        raise NotFoundError()


def _items(organization: Organization, lines: Sequence[OpeningLine]) -> dict[uuid.UUID, Item]:
    wanted = {line.item_id for line in lines}
    found = {x.pk: x for x in Item.objects.filter(organization=organization, pk__in=wanted)}
    if len(found) != len(wanted):
        raise NotFoundError()
    return found


def _check_costs(lines: Sequence[OpeningLine], items: dict[uuid.UUID, Item]) -> None:
    """Stock without a cost would be worth nothing: an item without a standard cost needs one on the line. A cost of
    zero may be said explicitly."""
    for number, line in enumerate(lines):
        if line.unit_cost is None and items[line.item_id].standard_cost is None:
            raise _invalid(
                f"lines[{number}].unit_cost",
                "Enter the unit cost: this item has no standard cost.",
                "একক দর দিন: এই পণ্যের কোনো আদর্শ দর নেই।",
                "cost_required",
            )


def _check_first(
    organization: Organization, warehouse_id: uuid.UUID, lines: Sequence[OpeningLine], items: dict[uuid.UUID, Item]
) -> None:
    if settings_selectors.get(ALLOW_ADDITIONAL_SETTING, org=organization, warehouse=warehouse_id):
        return
    opened = selectors.opened_items(organization, warehouse_id, items.keys())
    if not opened:
        return
    details: list[dict[str, object]] = [
        {
            "field": f"lines[{number}].item",
            "code": "already_opened",
            "message": f"{items[line.item_id].code} already has opening stock in this warehouse.",
        }
        for number, line in enumerate(lines)
        if line.item_id in opened
    ]
    raise UnprocessableError(
        "Opening stock was already posted for an item in this warehouse.",
        message_bn="এই গুদামে কোনো পণ্যের প্রারম্ভিক মজুত আগেই পোস্ট করা হয়েছে।",
        code="already_opened",
        details=details,
    )


def _lot_id(actor: User, organization: Organization, number: int, line: OpeningLine) -> uuid.UUID | None:
    lot_no = line.lot_no.strip()
    if not lot_no:
        if line.lot_id is None and (line.mfg_date or line.expiry_date):
            raise _invalid(
                f"lines[{number}].lot_no", "Dates belong to a lot: enter its number.", "লট নম্বর দিন।", "required"
            )
        return line.lot_id
    lot: InventoryLot | None = selectors.lots(organization).filter(item_id=line.item_id, lot_no=lot_no).first()
    if lot is None:
        data = {"item": line.item_id, "lot_no": lot_no, "mfg_date": line.mfg_date, "expiry_date": line.expiry_date}
        return units.create_lot(actor, organization, data).pk
    for name in ("mfg_date", "expiry_date"):
        given = getattr(line, name)
        if given is not None and given != getattr(lot, name):
            raise _invalid(
                f"lines[{number}].{name}",
                f"Lot {lot_no} already exists with another date.",
                f"{lot_no} লটটি অন্য তারিখসহ আগে থেকেই আছে।",
                "lot_date_differs",
            )
    return lot.pk


@transaction.atomic
def post_opening(
    actor: User,
    organization: Organization,
    warehouse_id: uuid.UUID,
    lines: Sequence[OpeningLine],
    idempotency_key: str,
    remarks: str = "",
) -> PostingResult:
    """Post the opening stock of one warehouse. 422 `already_opened`; 400 `cost_required`; otherwise the refusals of
    the posting service. A refusal writes nothing, the lots it would have made included."""
    check_may_post(actor, organization, warehouse_id)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [f"opening:{organization.pk}:{warehouse_id}"]
        )
    items = _items(organization, lines)
    # A replay is the posting service's to answer: the document it asks for is already there.
    if not selectors.key_used(organization, actor, idempotency_key):
        _check_costs(lines, items)
        _check_first(organization, warehouse_id, lines, items)
    status = selectors.statuses(organization).filter(code=STATUS).first()
    if status is None:
        raise NotFoundError()
    posted = tuple(
        PostingLine(
            item_id=line.item_id,
            qty=line.qty,
            uom_id=line.uom_id or items[line.item_id].base_uom_id,
            to_location_id=line.location_id,
            to_status_id=status.pk,
            lot_id=_lot_id(actor, organization, number, line),
            unit_cost=line.unit_cost,
            serial_no=line.serial_no.strip(),
            remarks=line.remarks,
        )
        for number, line in enumerate(lines)
    )
    request = PostingRequest(
        organization=organization,
        txn_type=TransactionType.OPENING,
        warehouse_id=warehouse_id,
        lines=posted,
        remarks=remarks,
    )
    return post_transaction(request, actor, idempotency_key)
