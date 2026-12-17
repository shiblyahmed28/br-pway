"""Demo master data (3.1): units with conversions, a small category tree and item types, for both demo organizations.
Idempotent: rows are found by (organization, code) and left alone when they exist."""

from __future__ import annotations

from decimal import Decimal

from core.common.seeding import SeedContext, SeedResult, seeder
from core.organizations.models import Organization

from .models import UOM, Category, ItemType, UomClass, UOMConversion

# code, name_en, name_bn, symbol, class, decimals allowed
UNITS = (
    ("PCS", "Piece", "পিস", "pcs", UomClass.COUNT, False),
    ("BOX", "Box", "বক্স", "box", UomClass.COUNT, False),
    ("SET", "Set", "সেট", "set", UomClass.COUNT, False),
    ("PAIR", "Pair", "জোড়া", "pair", UomClass.COUNT, False),
    ("REAM", "Ream", "রিম", "ream", UomClass.COUNT, False),
    ("DOZEN", "Dozen", "ডজন", "doz", UomClass.COUNT, False),
    ("ROLL", "Roll", "রোল", "roll", UomClass.COUNT, False),
    ("KG", "Kilogram", "কিলোগ্রাম", "kg", UomClass.WEIGHT, True),
    ("G", "Gram", "গ্রাম", "g", UomClass.WEIGHT, True),
    ("L", "Litre", "লিটার", "L", UomClass.VOLUME, True),
    ("ML", "Millilitre", "মিলিলিটার", "mL", UomClass.VOLUME, True),
    ("M", "Metre", "মিটার", "m", UomClass.LENGTH, True),
    ("CM", "Centimetre", "সেন্টিমিটার", "cm", UomClass.LENGTH, True),
)
# 1 from = factor to (a box of 12 is the packing the demo uses)
CONVERSIONS = (
    ("BOX", "PCS", "12"), ("DOZEN", "PCS", "12"), ("PAIR", "PCS", "2"),
    ("KG", "G", "1000"), ("L", "ML", "1000"), ("M", "CM", "100"),
)  # fmt: skip
# code, name_en, name_bn, parent code
CATEGORIES = (
    ("STATIONERY", "Stationery", "স্টেশনারি", None),
    ("PAPER", "Paper", "কাগজ", "STATIONERY"),
    ("ICT", "ICT Equipment", "আইসিটি সরঞ্জাম", None),
    ("ELECTRICAL", "Electrical", "বৈদ্যুতিক", None),
)
# code, name_en, name_bn, tracking, returnable
ITEM_TYPES = (
    ("CONSUMABLE", "Consumable", "ভোগ্যপণ্য", "BULK", False),
    ("ASSET", "Asset", "সম্পদ", "SERIALIZED", True),
    ("SPARE", "Spare part", "খুচরা যন্ত্রাংশ", "LOT", False),
)


def _seed_organization(organization: Organization) -> tuple[int, int]:
    created = existing = 0
    units: dict[str, UOM] = {}
    for code, name_en, name_bn, symbol, uom_class, decimals in UNITS:
        unit, made = UOM.objects.get_or_create(
            organization=organization,
            code=code,
            defaults={
                "name_en": name_en, "name_bn": name_bn, "symbol": symbol, "uom_class": uom_class,
                "decimals_allowed": decimals,
            },
        )  # fmt: skip
        units[code] = unit
        created, existing = created + made, existing + (not made)
    for from_code, to_code, factor in CONVERSIONS:
        _, made = UOMConversion.objects.get_or_create(
            organization=organization, from_uom=units[from_code], to_uom=units[to_code], item_id=None,
            defaults={"factor": Decimal(factor)},
        )  # fmt: skip
        created, existing = created + made, existing + (not made)
    categories: dict[str, Category] = {}
    for code, name_en, name_bn, parent_code in CATEGORIES:
        parent = categories.get(parent_code) if parent_code else None
        category, made = Category.objects.get_or_create(
            organization=organization, code=code, defaults={"name_en": name_en, "name_bn": name_bn, "parent": parent}
        )
        if made:
            category.path = f"{parent.path if parent else '/'}{category.pk}/"
            category.save(update_fields=["path"])
        categories[code] = category
        created, existing = created + made, existing + (not made)
    for code, name_en, name_bn, tracking, returnable in ITEM_TYPES:
        _, made = ItemType.objects.get_or_create(
            organization=organization, code=code,
            defaults={
                "name_en": name_en, "name_bn": name_bn, "default_tracking_mode": tracking,
                "is_returnable_default": returnable, "default_uom": units["PCS"],
            },
        )  # fmt: skip
        created, existing = created + made, existing + (not made)
    return created, existing


def _reset(ctx: SeedContext) -> int:
    removed = 0
    demo = {"organization__code__in": ("SPECTRUM-DEMO", "DEMO-2")}
    for model in (UOMConversion, ItemType):
        removed += model.objects.filter(**demo).delete()[0]
    for category in Category.objects.filter(**demo).order_by("-path"):  # children first: the parent link is PROTECT
        removed += category.delete()[0]
    return removed + UOM.objects.filter(**demo).delete()[0]


@seeder("masterdata", order=30, reset=_reset)
def seed_masterdata(ctx: SeedContext) -> SeedResult:
    created = existing = 0
    for organization in Organization.objects.filter(code__in=("SPECTRUM-DEMO", "DEMO-2")):
        made, there = _seed_organization(organization)
        created, existing = created + made, existing + there
    return SeedResult(created=created, existing=existing)
