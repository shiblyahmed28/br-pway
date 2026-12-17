"""All writes of the master data app (3.1), and `convert()`. Views stay thin; every write is audited in its own
transaction. Master data belongs to the whole organization, so changing it needs the permission organization-wide."""

from __future__ import annotations

import re
import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Model, Q

from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import ConflictError, PermissionDeniedError, ValidationFailed
from core.organizations.models import Organization
from core.rbac import selectors as rbac_selectors
from core.settings_registry import selectors as settings_selectors

from .models import UOM, Brand, Category, ItemType, Manufacturer, UOMConversion

MANAGE_UOM = "masterdata.uom.manage"
MANAGE_CATEGORY = "masterdata.category.manage"
CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9._-]{0,39}$")
QUANTUM = Decimal("0.000001")

UOM_FIELDS = ("code", "name_en", "name_bn", "symbol", "uom_class", "decimals_allowed", "is_active")
CATEGORY_FIELDS = ("code", "name_en", "name_bn", "parent_id", "is_active")
TYPE_FIELDS = (
    "code", "name_en", "name_bn", "default_tracking_mode", "default_uom_id", "default_category_id",
    "is_returnable_default", "is_active",
)  # fmt: skip
PARTNER_FIELDS = ("code", "name_en", "name_bn", "country", "is_active")  # brands and manufacturers
CONVERSION_FIELDS = ("from_uom_id", "to_uom_id", "factor", "item_id", "is_active")


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def _guard(actor: User, organization: Organization, permission: str) -> None:
    """Master data is shared by the whole organization, so holding the permission for one unit is not enough."""
    if not rbac_selectors.effective_scope(actor, organization, permission).everything:
        raise PermissionDeniedError(
            "Changing master data needs an organization-wide role.",
            message_bn="মাস্টার ডেটা পরিবর্তনের জন্য পুরো প্রতিষ্ঠানব্যাপী ভূমিকা প্রয়োজন।",
            code="scope_too_narrow",
        )


def _clean(data: dict[str, Any]) -> dict[str, Any]:
    return {k: v.strip() if isinstance(v, str) else v for k, v in data.items()}


def _check_code(code: str) -> str:
    code = code.strip().upper()
    if not CODE_RE.match(code):
        raise _invalid(
            "code",
            "The code uses capital letters, digits, '.', '_' and '-' (up to 40 characters).",
            "কোডে বড় হাতের অক্ষর, সংখ্যা, '.', '_' ও '-' (সর্বোচ্চ চল্লিশ অক্ষর) থাকতে পারে।",
        )
    return code


def _check_name(name: str) -> None:
    if not name.strip():
        raise _invalid("name_en", "Enter the English name.", "ইংরেজি নামটি দিন।", "required")


def _save_new(row: Any) -> None:
    """Insert, turning the per-organization unique code into a clean 409."""
    try:
        with transaction.atomic():
            row.save()
    except IntegrityError:
        raise ConflictError(
            "This code is already used.", message_bn="এই কোডটি ইতিমধ্যে ব্যবহৃত হয়েছে।", code="duplicate_code"
        ) from None


def _reference(model: type[Model], organization: Organization, pk: uuid.UUID | None, field: str) -> Any:
    """A unit, category or similar named in the body: it must be this organization's own and active. Another
    organization's row is reported as not found, so nothing about it leaks."""
    if pk is None:
        return None
    row = model.objects.filter(pk=pk, organization=organization).first()  # type: ignore[attr-defined]
    if row is None:
        raise _invalid(field, "Not found.", "পাওয়া যায়নি।", "not_found")
    if not row.is_active:
        raise _invalid(
            field,
            "This record is deactivated and cannot be used for new ones.",
            "এই রেকর্ডটি নিষ্ক্রিয়; নতুন রেকর্ডে ব্যবহার করা যাবে না।",
            "inactive",
        )
    return row


def _set_active(actor: User, row: Any, active: bool, prefix: str, fields: tuple[str, ...]) -> None:
    before = audit.snapshot(row, fields)
    row.updated_by = actor
    if active:
        row.reactivate()
    else:
        row.deactivate(actor)
    audit.record(actor, f"{prefix}.{'reactivated' if active else 'deactivated'}", row,
                 audit.diff(before, audit.snapshot(row, fields)))  # fmt: skip


# ---------------------------------------------------------------- units of measure
@transaction.atomic
def create_uom(actor: User, organization: Organization, data: dict[str, Any]) -> UOM:
    _guard(actor, organization, MANAGE_UOM)
    data = _clean(data)
    _check_name(data.get("name_en", ""))
    uom = UOM(
        organization=organization, code=_check_code(data["code"]), name_en=data["name_en"],
        name_bn=data.get("name_bn", ""), symbol=data.get("symbol", ""), uom_class=data["uom_class"],
        decimals_allowed=data.get("decimals_allowed", False), created_by=actor, updated_by=actor,
    )  # fmt: skip
    _save_new(uom)
    audit.record(actor, "masterdata.uom.created", uom, audit.diff({}, audit.snapshot(uom, UOM_FIELDS)))
    return uom


@transaction.atomic
def update_uom(actor: User, uom: UOM, data: dict[str, Any]) -> UOM:
    _guard(actor, uom.organization, MANAGE_UOM)
    data = _clean(data)
    before = audit.snapshot(uom, UOM_FIELDS)
    for name in ("name_en", "name_bn", "symbol", "decimals_allowed"):  # code and class stay as created
        if name in data:
            setattr(uom, name, data[name])
    _check_name(uom.name_en)
    uom.updated_by = actor
    uom.save()
    audit.record(actor, "masterdata.uom.updated", uom, audit.diff(before, audit.snapshot(uom, UOM_FIELDS)))
    return uom


@transaction.atomic
def set_uom_active(actor: User, uom: UOM, active: bool) -> UOM:
    _guard(actor, uom.organization, MANAGE_UOM)
    _set_active(actor, uom, active, "masterdata.uom", UOM_FIELDS)
    return uom


# ---------------------------------------------------------------- conversions
def _round(value: Decimal) -> Decimal:
    return value.quantize(QUANTUM, rounding=ROUND_HALF_UP)


def _same_rule(organization: Organization, a: UOM, b: UOM, item_id: uuid.UUID | None) -> Any:
    """An existing rule between the two units in either direction for the same item (or both generic)."""
    return UOMConversion.objects.filter(organization=organization, item_id=item_id).filter(
        Q(from_uom=a, to_uom=b) | Q(from_uom=b, to_uom=a)
    )


@transaction.atomic
def create_conversion(actor: User, organization: Organization, data: dict[str, Any]) -> UOMConversion:
    """`1 from = factor to`. A generic rule joins two units of one class; an item-specific one (`item_id`, 3.2) may
    join any two. A rule that was removed earlier is brought back with the new factor."""
    _guard(actor, organization, MANAGE_UOM)
    source = _reference(UOM, organization, data["from_uom"], "from_uom")
    target = _reference(UOM, organization, data["to_uom"], "to_uom")
    item_id = data.get("item_id")
    factor = Decimal(data["factor"])
    if source.pk == target.pk:
        raise _invalid("to_uom", "Choose two different units.", "দুটি ভিন্ন একক বেছে নিন।", "same_unit")
    if factor <= 0:
        raise _invalid("factor", "The factor must be greater than zero.", "গুণক শূন্যের বেশি হতে হবে।", "positive")
    if item_id is None and source.uom_class != target.uom_class:
        raise _invalid(
            "to_uom",
            "A rule for all items joins units of the same class. Use a rule for one item to cross classes.",
            "সব পণ্যের নিয়ম একই শ্রেণির এককের মধ্যে হয়। শ্রেণি পার হতে একটি পণ্যের নিয়ম ব্যবহার করুন।",
            "cross_class",
        )
    existing = _same_rule(organization, source, target, item_id).select_for_update().first()
    before: dict[str, Any] = {}
    if existing is not None and existing.is_active:
        raise ConflictError(
            "A conversion between these units already exists.",
            message_bn="এই দুটি এককের মধ্যে রূপান্তর আগেই আছে।",
            code="duplicate_conversion",
        )
    if existing is None:
        rule = UOMConversion(organization=organization, created_by=actor, item_id=item_id)
    else:  # removed earlier: the same pair, whichever way round it was written
        rule, before = existing, audit.snapshot(existing, CONVERSION_FIELDS)
        rule.is_active, rule.deactivated_at, rule.deactivated_by = True, None, None
    rule.from_uom, rule.to_uom, rule.factor, rule.updated_by = source, target, factor, actor
    _save_new(rule)
    audit.record(actor, "masterdata.uom_conversion.created", rule,
                 audit.diff(before, audit.snapshot(rule, CONVERSION_FIELDS)))  # fmt: skip
    return rule


@transaction.atomic
def update_conversion(actor: User, rule: UOMConversion, data: dict[str, Any]) -> UOMConversion:
    _guard(actor, rule.organization, MANAGE_UOM)
    before = audit.snapshot(rule, CONVERSION_FIELDS)
    factor = Decimal(data["factor"])
    if factor <= 0:
        raise _invalid("factor", "The factor must be greater than zero.", "গুণক শূন্যের বেশি হতে হবে।", "positive")
    rule.factor, rule.updated_by = factor, actor
    rule.save()
    audit.record(actor, "masterdata.uom_conversion.updated", rule,
                 audit.diff(before, audit.snapshot(rule, CONVERSION_FIELDS)))  # fmt: skip
    return rule


@transaction.atomic
def set_conversion_active(actor: User, rule: UOMConversion, active: bool) -> UOMConversion:
    _guard(actor, rule.organization, MANAGE_UOM)
    if active:
        _reference(UOM, rule.organization, rule.from_uom_id, "from_uom")
        _reference(UOM, rule.organization, rule.to_uom_id, "to_uom")
    _set_active(actor, rule, active, "masterdata.uom_conversion", CONVERSION_FIELDS)
    return rule


def convert(qty: Decimal | int | str, from_uom: UOM, to_uom: UOM, item: Any = None) -> Decimal:
    """`qty` of `from_uom` expressed in `to_uom`, rounded half up to 6 decimals.

    Looks for the rule of the item first, then the generic one; a rule works in both directions (dividing, not
    multiplying by a rounded inverse, so BOX(12) -> PCS -> BOX is exact). Units of different classes convert only
    through a rule of the item. There is no chaining of rules. Raises `ValidationFailed` (`no_conversion`) when
    nothing applies.
    """
    if isinstance(qty, float):
        raise TypeError("Quantities are Decimal, never float.")
    amount = Decimal(qty)
    if from_uom.organization_id != to_uom.organization_id:
        raise _invalid("to_uom", "Not found.", "পাওয়া যায়নি।", "not_found")
    if from_uom.pk == to_uom.pk:
        return _round(amount)
    item_id = getattr(item, "pk", item)
    for scope in ([item_id, None] if item_id is not None else [None]):
        rules = UOMConversion.objects.filter(
            organization_id=from_uom.organization_id, item_id=scope, is_active=True
        ).filter(Q(from_uom=from_uom, to_uom=to_uom) | Q(from_uom=to_uom, to_uom=from_uom))
        rule = rules.first()
        if rule is None or (scope is None and from_uom.uom_class != to_uom.uom_class):
            continue
        return _round(amount * rule.factor if rule.from_uom_id == from_uom.pk else amount / rule.factor)
    raise _invalid(
        "to_uom",
        f"There is no conversion from {from_uom.code} to {to_uom.code}.",
        f"{from_uom.code} থেকে {to_uom.code}-এ কোনো রূপান্তর নেই।",
        "no_conversion",
    )


# ---------------------------------------------------------------- categories
def max_depth(organization: Organization) -> int:
    return int(settings_selectors.get("masterdata.category_max_depth", org=organization))


def _check_depth(organization: Organization, deepest: int) -> None:
    limit = max_depth(organization)
    if deepest > limit:
        raise _invalid(
            "parent",
            f"The category tree can be {limit} levels deep.",
            f"ক্যাটাগরি ট্রি সর্বোচ্চ {limit} স্তরের হতে পারে।",
            "too_deep",
        )


@transaction.atomic
def create_category(actor: User, organization: Organization, data: dict[str, Any]) -> Category:
    _guard(actor, organization, MANAGE_CATEGORY)
    data = _clean(data)
    _check_name(data.get("name_en", ""))
    parent = _reference(Category, organization, data.get("parent"), "parent")
    _check_depth(organization, (parent.depth if parent else 0) + 1)
    category = Category(
        organization=organization, code=_check_code(data["code"]), name_en=data["name_en"],
        name_bn=data.get("name_bn", ""), parent=parent, created_by=actor, updated_by=actor,
    )  # fmt: skip
    _save_new(category)
    category.path = f"{parent.path if parent else '/'}{category.pk}/"
    Category.objects.filter(pk=category.pk).update(path=category.path)
    audit.record(actor, "masterdata.category.created", category,
                 audit.diff({}, audit.snapshot(category, CATEGORY_FIELDS)))  # fmt: skip
    return category


@transaction.atomic
def update_category(actor: User, category: Category, data: dict[str, Any]) -> Category:
    _guard(actor, category.organization, MANAGE_CATEGORY)
    data = _clean(data)
    before = audit.snapshot(category, CATEGORY_FIELDS)
    for name in ("name_en", "name_bn"):  # code stays as created; the parent changes only through `move`
        if name in data:
            setattr(category, name, data[name])
    _check_name(category.name_en)
    category.updated_by = actor
    category.save()
    audit.record(actor, "masterdata.category.updated", category,
                 audit.diff(before, audit.snapshot(category, CATEGORY_FIELDS)))  # fmt: skip
    return category


@transaction.atomic
def move_category(actor: User, category: Category, parent_id: uuid.UUID | None) -> Category:
    """Put a category (and everything under it) below another one, or at the top (`None`)."""
    _guard(actor, category.organization, MANAGE_CATEGORY)
    organization = category.organization
    category = Category.objects.select_for_update().get(pk=category.pk)
    parent = _reference(Category, organization, parent_id, "parent")
    if parent is not None and (parent.pk == category.pk or parent.path.startswith(category.path)):
        raise _invalid(
            "parent",
            "A category cannot be moved under itself or one of its own sub-categories.",
            "একটি ক্যাটাগরি নিজের বা নিজের উপ-ক্যাটাগরির অধীনে সরানো যায় না।",
            "cycle",
        )
    subtree = list(
        Category.objects.select_for_update().filter(organization=organization, path__startswith=category.path)
    )
    height = max(c.depth for c in subtree) - category.depth
    _check_depth(organization, (parent.depth if parent else 0) + 1 + height)
    before = audit.snapshot(category, CATEGORY_FIELDS) | {"path": category.path}
    old_path = category.path
    new_path = f"{parent.path if parent else '/'}{category.pk}/"
    for node in subtree:
        node.path = new_path + node.path[len(old_path) :]
        node.updated_by = actor
    category = next(node for node in subtree if node.pk == category.pk)
    category.parent = parent
    Category.objects.bulk_update(subtree, ["path", "updated_by"])
    category.save(update_fields=["parent"])
    audit.record(actor, "masterdata.category.moved", category,
                 audit.diff(before, audit.snapshot(category, CATEGORY_FIELDS) | {"path": category.path}))  # fmt: skip
    return category


@transaction.atomic
def set_category_active(actor: User, category: Category, active: bool) -> Category:
    _guard(actor, category.organization, MANAGE_CATEGORY)
    if not active and category.children.filter(is_active=True).exists():
        raise ConflictError(
            "Deactivate or move its sub-categories first.",
            message_bn="আগে এর উপ-ক্যাটাগরিগুলো নিষ্ক্রিয় করুন বা সরান।",
            code="has_active_children",
        )
    if (
        active
        and category.parent_id is not None
        and not Category.objects.filter(pk=category.parent_id, is_active=True).exists()
    ):
        raise ConflictError(
            "Reactivate its parent category first.",
            message_bn="আগে এর মূল ক্যাটাগরি সক্রিয় করুন।",
            code="parent_inactive",
        )
    _set_active(actor, category, active, "masterdata.category", CATEGORY_FIELDS)
    return category


# ---------------------------------------------------------------- item types
def _type_references(organization: Organization, data: dict[str, Any], current: ItemType | None) -> dict[str, Any]:
    """The unit and category of a type, checked only when they are being set (a type keeps working after its category
    was deactivated; it just cannot be pointed at one)."""
    found: dict[str, Any] = {}
    for field, model in (("default_uom", UOM), ("default_category", Category)):
        if field not in data:
            continue
        unchanged = current is not None and data[field] == getattr(current, f"{field}_id")
        found[field] = getattr(current, field) if unchanged else _reference(model, organization, data[field], field)
    return found


@transaction.atomic
def create_item_type(actor: User, organization: Organization, data: dict[str, Any]) -> ItemType:
    _guard(actor, organization, MANAGE_CATEGORY)
    data = _clean(data)
    _check_name(data.get("name_en", ""))
    item_type = ItemType(
        organization=organization, code=_check_code(data["code"]), name_en=data["name_en"],
        name_bn=data.get("name_bn", ""), created_by=actor, updated_by=actor,
        default_tracking_mode=data.get("default_tracking_mode", "BULK"),
        is_returnable_default=data.get("is_returnable_default", False),
        **_type_references(organization, data, None),
    )  # fmt: skip
    _save_new(item_type)
    audit.record(actor, "masterdata.item_type.created", item_type,
                 audit.diff({}, audit.snapshot(item_type, TYPE_FIELDS)))  # fmt: skip
    return item_type


@transaction.atomic
def update_item_type(actor: User, item_type: ItemType, data: dict[str, Any]) -> ItemType:
    _guard(actor, item_type.organization, MANAGE_CATEGORY)
    data = _clean(data)
    before = audit.snapshot(item_type, TYPE_FIELDS)
    for field, row in _type_references(item_type.organization, data, item_type).items():
        setattr(item_type, field, row)
    for name in ("name_en", "name_bn", "default_tracking_mode", "is_returnable_default"):
        if name in data:
            setattr(item_type, name, data[name])
    _check_name(item_type.name_en)
    item_type.updated_by = actor
    item_type.save()
    audit.record(actor, "masterdata.item_type.updated", item_type,
                 audit.diff(before, audit.snapshot(item_type, TYPE_FIELDS)))  # fmt: skip
    return item_type


@transaction.atomic
def set_item_type_active(actor: User, item_type: ItemType, active: bool) -> ItemType:
    _guard(actor, item_type.organization, MANAGE_CATEGORY)
    _set_active(actor, item_type, active, "masterdata.item_type", TYPE_FIELDS)
    return item_type


# ---------------------------------------------------------------- brands and manufacturers
def _create_partner(actor: User, organization: Organization, model: Any, data: dict[str, Any], prefix: str) -> Any:
    _guard(actor, organization, MANAGE_CATEGORY)
    data = _clean(data)
    _check_name(data.get("name_en", ""))
    row = model(
        organization=organization, code=_check_code(data["code"]), name_en=data["name_en"],
        name_bn=data.get("name_bn", ""), country=data.get("country", ""), created_by=actor, updated_by=actor,
    )  # fmt: skip
    _save_new(row)
    audit.record(actor, f"{prefix}.created", row, audit.diff({}, audit.snapshot(row, PARTNER_FIELDS)))
    return row


def _update_partner(actor: User, row: Any, data: dict[str, Any], prefix: str) -> Any:
    _guard(actor, row.organization, MANAGE_CATEGORY)
    data = _clean(data)
    before = audit.snapshot(row, PARTNER_FIELDS)
    for name in ("name_en", "name_bn", "country"):
        if name in data:
            setattr(row, name, data[name])
    _check_name(row.name_en)
    row.updated_by = actor
    row.save()
    audit.record(actor, f"{prefix}.updated", row, audit.diff(before, audit.snapshot(row, PARTNER_FIELDS)))
    return row


@transaction.atomic
def create_brand(actor: User, organization: Organization, data: dict[str, Any]) -> Brand:
    return _create_partner(actor, organization, Brand, data, "masterdata.brand")


@transaction.atomic
def update_brand(actor: User, brand: Brand, data: dict[str, Any]) -> Brand:
    return _update_partner(actor, brand, data, "masterdata.brand")


@transaction.atomic
def set_brand_active(actor: User, brand: Brand, active: bool) -> Brand:
    _guard(actor, brand.organization, MANAGE_CATEGORY)
    _set_active(actor, brand, active, "masterdata.brand", PARTNER_FIELDS)
    return brand


@transaction.atomic
def create_manufacturer(actor: User, organization: Organization, data: dict[str, Any]) -> Manufacturer:
    return _create_partner(actor, organization, Manufacturer, data, "masterdata.manufacturer")


@transaction.atomic
def update_manufacturer(actor: User, manufacturer: Manufacturer, data: dict[str, Any]) -> Manufacturer:
    return _update_partner(actor, manufacturer, data, "masterdata.manufacturer")


@transaction.atomic
def set_manufacturer_active(actor: User, manufacturer: Manufacturer, active: bool) -> Manufacturer:
    _guard(actor, manufacturer.organization, MANAGE_CATEGORY)
    _set_active(actor, manufacturer, active, "masterdata.manufacturer", PARTNER_FIELDS)
    return manufacturer
