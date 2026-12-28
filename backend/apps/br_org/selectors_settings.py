"""Reads for the master settings screen: the rows of the table by group, each with its settings, and the history."""

from __future__ import annotations

from typing import Any

from core.organizations.models import Organization
from core.settings_registry import registry, selectors

from .master_rows import GROUPS
from .models import Office


def _setting(key: str, organization: Organization, stores: dict[Any, Office]) -> dict[str, Any]:
    shown = selectors.describe(registry.definition(key), organization)
    own = selectors.store_values(key, organization)
    shown["stores"] = sorted(
        ({"office": stores[w].key, "value": value} for w, value in own.items() if w in stores),
        key=lambda x: str(x["office"]),
    )
    return shown


def _stores(organization: Organization) -> dict[Any, Office]:
    rows = Office.objects.filter(organization=organization, warehouse__isnull=False)
    return {o.warehouse_id: o for o in rows}


def grouped(organization: Organization) -> list[dict[str, Any]]:
    stores = _stores(organization)
    rows = registry.master_rows()
    return [
        {
            "group": code, "name_en": en, "name_bn": bn,
            "rows": [
                {
                    "code": r.code, "name_en": r.name_en, "name_bn": r.name_bn,
                    "says_en": r.says_en, "says_bn": r.says_bn,
                    "default_en": r.default_en, "default_bn": r.default_bn,
                    "per_store": r.per_store, "place": r.place, "built_in": r.built_in,
                    "settings": [_setting(k, organization, stores) for k in r.keys],
                }
                for r in rows if r.group == code
            ],
        }
        for code, en, bn in GROUPS
    ]  # fmt: skip


def history(organization: Organization, key: str) -> list[dict[str, Any]]:
    stores = _stores(organization)
    return [
        {
            "at": c.created_at, "by": (c.created_by.display_name or c.created_by.username) if c.created_by else "",
            "office": stores[c.warehouse_id].key if c.warehouse_id in stores else None,
            "old": c.old_value, "new": c.new_value, "reason": c.reason,
        }
        for c in selectors.history(key, organization)[:200]
    ]  # fmt: skip
