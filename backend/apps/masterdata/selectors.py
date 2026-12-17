"""Reads of the master data app. Every one starts from the active organization (invariant 11)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping
from typing import Any

from django.core.exceptions import ValidationError
from django.db.models import Exists, OuterRef, Q, QuerySet

from core.organizations.models import Organization

from .models import (
    UOM,
    Brand,
    Category,
    CustomFieldDefinition,
    CustomFieldValue,
    Item,
    ItemType,
    Manufacturer,
    UOMConversion,
)


def uoms(organization: Organization) -> QuerySet[UOM]:
    return UOM.objects.for_org(organization)


def conversions(organization: Organization) -> QuerySet[UOMConversion]:
    return UOMConversion.objects.for_org(organization).select_related("from_uom", "to_uom")


def categories(organization: Organization) -> QuerySet[Category]:
    return Category.objects.for_org(organization)


def item_types(organization: Organization) -> QuerySet[ItemType]:
    return ItemType.objects.for_org(organization)


def brands(organization: Organization) -> QuerySet[Brand]:
    return Brand.objects.for_org(organization)


def manufacturers(organization: Organization) -> QuerySet[Manufacturer]:
    return Manufacturer.objects.for_org(organization)


def category_tree(organization: Organization, *, include_inactive: bool = False) -> list[dict[str, Any]]:
    """The whole tree as nested dicts (`children`), ordered by code. A deactivated category hides its subtree unless
    `include_inactive`."""
    rows = categories(organization).order_by("path")
    if not include_inactive:
        rows = rows.filter(is_active=True)
    nodes: dict[Any, dict[str, Any]] = {}
    roots: list[dict[str, Any]] = []
    for row in rows.order_by("code"):
        nodes[row.pk] = {
            "id": row.pk, "code": row.code, "name_en": row.name_en, "name_bn": row.name_bn,
            "parent": row.parent_id, "depth": row.depth, "is_active": row.is_active, "children": [],
        }  # fmt: skip
    for row in rows.order_by("code"):
        node = nodes[row.pk]
        parent = nodes.get(row.parent_id)
        (parent["children"] if parent else roots).append(node)
    return roots


# ---------------------------------------------------------------- items and custom fields
def items(organization: Organization) -> QuerySet[Item]:
    return Item.objects.for_org(organization)


def custom_fields(organization: Organization) -> QuerySet[CustomFieldDefinition]:
    return CustomFieldDefinition.objects.for_org(organization)


def search_items(queryset: QuerySet[Item], term: str) -> QuerySet[Item]:
    """Items whose names (English or Bangla), SKU, legacy code or a searchable custom field value contain `term`, any
    case. The `icontains` lookups run as `UPPER(col) LIKE UPPER('%term%')`, which the trigram indexes serve."""
    term = term.strip()
    if not term:
        return queryset
    in_a_field = CustomFieldValue.objects.filter(
        entity_id=OuterRef("pk"),
        definition__is_searchable=True,
        definition__is_active=True,
        value_text__icontains=term,
    )
    return queryset.filter(
        Q(name_en__icontains=term)
        | Q(name_bn__icontains=term)
        | Q(code__icontains=term)
        | Q(legacy_code__icontains=term)
        | Exists(in_a_field)
    )


def filter_items(organization: Organization, queryset: QuerySet[Item], params: Mapping[str, str]) -> QuerySet[Item]:
    """`?category=` (the category and everything below it), `?sku=`, `?search=` and `?cf.<code>=<text>` (a custom field
    equals the text, any case). The other filters (`item_type`, `brand`, ...) are plain whitelisted fields of the view.
    """
    if category := params.get("category"):
        try:
            found = categories(organization).filter(pk=category).first()
        except (ValueError, ValidationError):
            found = None
        queryset = queryset.filter(category__path__startswith=found.path) if found else queryset.none()
    if sku := params.get("sku"):
        queryset = queryset.filter(code=sku.strip().upper())
    for name, wanted in params.items():
        if name.startswith("cf.") and len(name) > 3:
            has_value = CustomFieldValue.objects.filter(
                entity_id=OuterRef("pk"),
                definition__code=name[3:],
                definition__entity="ITEM",
                value_text__iexact=wanted,
            )
            queryset = queryset.filter(Exists(has_value))
    return search_items(queryset, params.get("search", ""))


def custom_values_for(rows: Iterable[Item]) -> dict[uuid.UUID, dict[str, Any]]:
    """`{item id: {field code: value}}` for the active fields that apply to each item."""
    rows = list(rows)
    if not rows:
        return {}
    by_item = {row.pk: row for row in rows}
    values = CustomFieldValue.objects.filter(entity_id__in=by_item, definition__is_active=True).select_related(
        "definition"
    )
    found: dict[uuid.UUID, dict[str, Any]] = {pk: {} for pk in by_item}
    for value in values:
        definition = value.definition
        if definition.item_type_id in (None, by_item[value.entity_id].item_type_id):
            found[value.entity_id][definition.code] = value.value
    return found
