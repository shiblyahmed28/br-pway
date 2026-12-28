"""The one way BR code reads a master setting: the store's own value, else the general one, else the default."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from core.settings_registry import selectors

from .models import Office


def setting(key: str, office: Office | None = None, at: datetime | None = None) -> Any:
    """The value of `key` for `office` (None: the general rule), now or as it was at the moment `at`."""
    from . import services

    organization = office.organization if office is not None else services.br_organization()
    warehouse_id = office.warehouse_id if office is not None else None
    if at is not None:
        return selectors.value_at(key, at, org=organization, warehouse=warehouse_id)
    return selectors.get(key, org=organization, warehouse=warehouse_id)
