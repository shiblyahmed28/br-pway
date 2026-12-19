"""Rows of the reports that read stock (8.3). Every function takes the concrete warehouses the caller may see: an empty
collection gives no rows, never everything. Rows are dicts keyed like the report's columns."""

from __future__ import annotations

import uuid
from collections.abc import Collection, Mapping
from typing import Any

from django.db.models import Case, DecimalField, ExpressionWrapper, F, QuerySet, Sum, Value, When

from core.organizations.models import Organization

from . import selectors
from .models import InventoryBalance

_MONEY: DecimalField = DecimalField(max_digits=20, decimal_places=6)


def stock_balance(
    organization: Organization,
    warehouse_ids: Collection[uuid.UUID],
    filters: Mapping[str, Any],
    *,
    combined: bool,
) -> QuerySet[InventoryBalance, Any]:
    """Stock that counts as stock, one row per item and warehouse, or per item over all of them (`combined`)."""
    balances = selectors.stock_balances(organization, warehouse_ids, filters).filter(status__counts_as_stock=True)
    group = {
        "item_key": F("item_id"),
        "sku": F("item__code"),
        "item_name_en": F("item__name_en"),
        "item_name_bn": F("item__name_bn"),
        "category_name_en": F("item__category__name_en"),
        "category_name_bn": F("item__category__name_bn"),
        "unit_code": F("item__base_uom__code"),
    }
    order = ["sku", "item_key"]
    if not combined:
        group |= {
            "warehouse_key": F("warehouse_id"),
            "warehouse_code": F("warehouse__code"),
            "warehouse_name_en": F("warehouse__name_en"),
            "warehouse_name_bn": F("warehouse__name_bn"),
        }
        order = ["warehouse_code", "warehouse_key", *order]
    return (
        balances.annotate(worth=selectors._worth())
        .values(**group)
        .annotate(on_hand_sum=Sum("on_hand"), reserved_sum=Sum("reserved"), value=Sum("worth"))
        .annotate(
            available=F("on_hand_sum") - F("reserved_sum"),
            unit_cost=Case(
                When(on_hand_sum__gt=0, then=ExpressionWrapper(F("value") / F("on_hand_sum"), output_field=_MONEY)),
                default=Value(None),
                output_field=_MONEY,
            ),
        )
        .order_by(*order)
    )
