"""Reads of the master data app. Every one starts from the active organization (invariant 11)."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from core.organizations.models import Organization

from .models import UOM, Brand, Category, ItemType, Manufacturer, UOMConversion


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
