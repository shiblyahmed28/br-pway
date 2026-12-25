"""br_items business rules: item profile, office settings, reorder levels, the BR masters (pools, grades, units) and
the below-reorder detection. Stock itself is only ever changed by core's posting service."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.br_comms.notify.services import emit
from apps.br_org.models import Office
from apps.inventory.models import InventoryBalance, InventoryMovement, StockGrade, StockPool
from apps.inventory.services import pools as pool_services
from apps.masterdata import services as masterdata_services
from apps.masterdata.models import UOM, DisplayFormat, Item, UomClass
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import NotFoundError, ValidationFailed
from core.organizations.models import Organization

from . import selectors
from .models import BrItemProfile, ItemOfficeSetting, ReorderCrossing, ReorderLevel

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------- the BR masters (pool, grade, unit)
# code, name_en, name_bn, sort, colour (docs/mockup/theme.html tokens: pool chips)
POOLS = (
    ("IMP", "Imprest Stock", "ইমপ্রেস স্টক", 1, "#0F766E"),
    ("SAR", "S A Return Stock", "এস এ রিটার্ন স্টক", 2, "#7C3AED"),
    ("CON", "Consumable Stock", "কনজিউমেবল স্টক", 3, "#D97706"),
    ("PET", "Petty Stock", "পেটি স্টক", 4, "#2563EB"),
    ("RLF", "Relief Train Stock", "রিলিফ ট্রেন স্টক", 5, "#DC2626"),
)
# code, name_en, name_bn, sort, value factor (a used or unserviceable item counts for less in a valuation)
GRADES = (
    ("NEW", "New", "নতুন", 1, "1"),
    ("SH", "S/H (second hand)", "এস/এইচ", 2, "1"),
    ("US", "U/S (unserviceable)", "ইউ/এস", 3, "1"),
)
# code, name_en, name_bn, symbol, class, decimals allowed, display format
UNITS = (
    ("NOS", "Number", "টা (nos)", "nos", UomClass.COUNT, False, DisplayFormat.DECIMAL),
    ("SET", "Set", "সেট", "set", UomClass.COUNT, False, DisplayFormat.DECIMAL),
    ("DOZEN", "Dozen", "ডজন", "doz", UomClass.COUNT, False, DisplayFormat.DECIMAL),
    ("LITRE", "Litre", "লিটার", "L", UomClass.VOLUME, True, DisplayFormat.DECIMAL),
    ("POUND", "Pound", "পাউন্ড", "lb", UomClass.WEIGHT, True, DisplayFormat.DECIMAL),
    ("GALLON", "Gallon", "গ্যালন", "gal", UomClass.VOLUME, True, DisplayFormat.DECIMAL),
    ("CUFT", "Cubic foot", "ঘনফুট", "cft", UomClass.VOLUME, True, DisplayFormat.DECIMAL),
    ("FT", "Foot", "ফুট", "ft", UomClass.LENGTH, True, DisplayFormat.FT_IN),
)


def ensure_masters(actor: User, organization: Organization) -> dict[str, int]:
    """Seed BR's pools, grades and units through core's services. Idempotent: found by code, never overwritten (an
    administrator's own wording survives). Returns how many of each were created."""
    made = {"pools": 0, "grades": 0, "units": 0}
    have_pools = set(StockPool.objects.for_org(organization).values_list("code", flat=True))
    for code, name_en, name_bn, sort, color in POOLS:
        if code not in have_pools:
            pool_services.create(
                StockPool,
                actor,
                organization,
                {"code": code, "name_en": name_en, "name_bn": name_bn, "sort": sort, "color": color},
            )
            made["pools"] += 1
    have_grades = set(StockGrade.objects.for_org(organization).values_list("code", flat=True))
    for code, name_en, name_bn, sort, factor in GRADES:
        if code not in have_grades:
            pool_services.create(
                StockGrade,
                actor,
                organization,
                {"code": code, "name_en": name_en, "name_bn": name_bn, "sort": sort, "value_factor": Decimal(factor)},
            )
            made["grades"] += 1
    have_units = set(UOM.objects.for_org(organization).values_list("code", flat=True))
    for code, name_en, name_bn, symbol, uom_class, decimals, display in UNITS:
        if code not in have_units:
            masterdata_services.create_uom(
                actor, organization,
                {"code": code, "name_en": name_en, "name_bn": name_bn, "symbol": symbol, "uom_class": uom_class,
                 "decimals_allowed": decimals, "display_format": display},
            )  # fmt: skip
            made["units"] += 1
    return made


# ---------------------------------------------------------------- helpers
def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def _item(organization: Organization, item_id: uuid.UUID) -> Item:
    item = selectors.item_of(organization, item_id)
    if item is None:
        raise NotFoundError()
    return item


def _non_negative(field: str, value: Decimal | None) -> None:
    if value is not None and value < 0:
        raise _invalid(field, "It cannot be negative.", "ঋণাত্মক হতে পারে না।", "negative")


PROFILE_FIELDS = ("gauge", "rail_section", "sanction_scale_default", "spec_bn", "spec_en", "legacy_names")


# ---------------------------------------------------------------- the item profile
@transaction.atomic
def save_profile(
    actor: User,
    organization: Organization,
    item_id: uuid.UUID,
    data: dict[str, Any],
    allowed_pool_ids: Sequence[uuid.UUID] | None = None,
) -> BrItemProfile:
    """Create or change the BR attributes of an item. `allowed_pool_ids` replaces the pools the item may be held in
    (core's `ItemPool`; empty list: every pool); None leaves them as they are."""
    item = _item(organization, item_id)
    _non_negative("sanction_scale_default", data.get("sanction_scale_default"))
    profile = BrItemProfile.objects.select_for_update().filter(item=item).first()
    before = {} if profile is None else {f: str(getattr(profile, f)) for f in PROFILE_FIELDS}
    if profile is None:
        profile = BrItemProfile(organization=organization, item=item, created_by=actor)
    for name in PROFILE_FIELDS:
        if name in data:
            setattr(profile, name, data[name])
    profile.updated_by = actor
    profile.save()
    if allowed_pool_ids is not None:
        pool_services.set_item_pools(actor, organization, item.pk, list(allowed_pool_ids))
    after = {f: str(getattr(profile, f)) for f in PROFILE_FIELDS}
    audit.record(actor, "br_items.profile.saved", item, audit.diff(before, after), organization=organization)
    return profile


# ---------------------------------------------------------------- office settings and reorder levels
@transaction.atomic
def save_office_setting(
    actor: User, organization: Organization, item_id: uuid.UUID, office: Office, data: dict[str, Any]
) -> ItemOfficeSetting:
    """The caller has already checked that `office` is in their reach."""
    item = _item(organization, item_id)
    _non_negative("sanction_scale", data.get("sanction_scale"))
    row = ItemOfficeSetting.objects.select_for_update().filter(item=item, office=office).first()
    before = {} if row is None else {"sanction_scale": str(row.sanction_scale), "is_enabled": str(row.is_enabled)}
    if row is None:
        row = ItemOfficeSetting(organization=organization, item=item, office=office, created_by=actor)
    for name in ("sanction_scale", "is_enabled"):
        if name in data:
            setattr(row, name, data[name])
    row.updated_by = actor
    row.save()
    after = {"sanction_scale": str(row.sanction_scale), "is_enabled": str(row.is_enabled)}
    audit.record(actor, "br_items.office_setting.saved", item, audit.diff(before, after), organization=organization)
    return row


@transaction.atomic
def save_reorder_level(
    actor: User,
    organization: Organization,
    item_id: uuid.UUID,
    pool_id: uuid.UUID,
    office: Office | None,
    level: Decimal | None,
) -> ReorderLevel | None:
    """Set the level of an item in a pool, for one office or (office None) as the default. `level` None removes it.
    Moves the next check of this item: a posting decides whether it is below."""
    item = _item(organization, item_id)
    pool = StockPool.objects.for_org(organization).filter(pk=pool_id, is_active=True).first()
    if pool is None:
        raise NotFoundError()
    _non_negative("level", level)
    row = ReorderLevel.objects.select_for_update().filter(item=item, pool=pool, office=office).first()
    before = {"level": "" if row is None else str(row.level)}
    if level is None:
        if row is not None:
            row.delete()
        audit.record(
            actor, "br_items.reorder.saved", item, audit.diff(before, {"level": ""}), organization=organization
        )
        return None
    if row is None:
        row = ReorderLevel(organization=organization, item=item, pool=pool, office=office, created_by=actor)
    row.level, row.updated_by = level, actor
    row.save()
    audit.record(
        actor, "br_items.reorder.saved", item, audit.diff(before, {"level": str(level)}), organization=organization
    )
    return row


def reorder_level(item_id: uuid.UUID, pool_id: uuid.UUID, office_id: uuid.UUID | None) -> Decimal | None:
    return selectors.reorder_level(item_id, pool_id, office_id)


def sanction_scale(item_id: uuid.UUID, office_id: uuid.UUID | None) -> Decimal | None:
    return selectors.sanction_scale(item_id, office_id)


# ---------------------------------------------------------------- below-reorder detection
def pool_balance(item_id: uuid.UUID, pool_id: uuid.UUID, warehouse_id: uuid.UUID) -> Decimal:
    """What a store can issue of an item in a pool (all grades): on hand less reserved, in issuable statuses."""
    rows = InventoryBalance.objects.filter(
        item_id=item_id, pool_id=pool_id, warehouse_id=warehouse_id, status__available_for_issue=True
    ).aggregate(on_hand=Sum("on_hand"), reserved=Sum("reserved"))
    return (rows["on_hand"] or Decimal(0)) - (rows["reserved"] or Decimal(0))


@transaction.atomic
def check_reorder(item_id: uuid.UUID, pool_id: uuid.UUID, office: Office) -> bool:
    """Compare one stock line with its level and keep which side it was last seen on. Emits `br.stock.below_reorder`
    once when it goes from at or above to below; coming back above only resets. Returns True when the event went out."""
    if office.warehouse_id is None:
        return False
    level = selectors.reorder_level(item_id, pool_id, office.pk)
    crossing = (
        ReorderCrossing.objects.select_for_update().filter(item_id=item_id, pool_id=pool_id, office=office).first()
    )
    if level is None and crossing is None:
        return False
    qty = pool_balance(item_id, pool_id, office.warehouse_id)
    below = level is not None and qty < level
    if crossing is None:
        crossing, _ = ReorderCrossing.objects.get_or_create(
            item_id=item_id, pool_id=pool_id, office=office, defaults={"organization_id": office.organization_id}
        )
    if below == crossing.is_below:
        return False
    crossing.is_below, crossing.changed_at = below, timezone.now()
    crossing.save(update_fields=["is_below", "changed_at", "updated_at"])
    if not below:
        return False
    item = Item.objects.get(pk=item_id)
    emit(
        "br.stock.below_reorder",
        office=office,
        ref=("item", str(item_id)),
        context={
            "item_name_bn": item.name_bn or item.name_en,
            "item_name_en": item.name_en or item.name_bn,
            "qty": str(qty),
            "level": str(level),
            "pool": str(pool_id),
        },
    )
    return True


def check_after_posting(transaction_id: uuid.UUID) -> int:
    """Run `check_reorder` for every item, pool and store a posted transaction touched. Returns events sent."""
    lines = set(
        InventoryMovement.objects.filter(txn_id=transaction_id).values_list("item_id", "pool_id", "warehouse_id")
    )
    offices = {o.warehouse_id: o for o in Office.objects.filter(warehouse_id__in={w for _, _, w in lines})}
    sent = 0
    for item_id, pool_id, warehouse_id in lines:
        office = offices.get(warehouse_id)
        if office is not None:
            sent += check_reorder(item_id, pool_id, office)
    return sent


def recheck_all() -> int:
    """Repair a missed crossing (the check runs after commit, so a failed handler is only logged): run `check_reorder`
    for every stock line that has a level or a remembered side. Returns the events sent. Beat: every morning."""
    lines: set[tuple[uuid.UUID, uuid.UUID, uuid.UUID]] = set(
        ReorderCrossing.objects.values_list("item_id", "pool_id", "office_id")
    )
    for item_id, pool_id, office_id in ReorderLevel.objects.values_list("item_id", "pool_id", "office_id"):
        if office_id is not None:
            lines.add((item_id, pool_id, office_id))
        else:  # the default level applies to every store that holds the item in that pool
            held = InventoryBalance.objects.filter(item_id=item_id, pool_id=pool_id).values_list(
                "warehouse_id", flat=True
            )
            lines.update(
                (item_id, pool_id, o) for o in Office.objects.filter(warehouse_id__in=held).values_list("pk", flat=True)
            )
    offices = {o.pk: o for o in Office.objects.filter(pk__in={o for _, _, o in lines})}
    sent = 0
    for item_id, pool_id, office_id in sorted(lines, key=str):
        sent += check_reorder(item_id, pool_id, offices[office_id])
    return sent
