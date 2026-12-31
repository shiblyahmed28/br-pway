"""br_reports: proves the B.R.E/1730 (14.3). For every row opening + receipts - issues is what the ledger holds at the
end of the month, and every closing is the opening of the month that follows. `manage.py br_return_check` runs it."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import Min
from django.utils import timezone

from apps.br_org.models import Office
from apps.inventory import selectors as inventory

from .bre1730 import DHAKA, Return, build_return


def following(year: int, month: int) -> tuple[int, int]:
    return year + month // 12, month % 12 + 1


def months_of(office: Office) -> list[tuple[int, int]]:
    """Every month from the first movement of the store up to this one."""
    first: date | None = inventory.store_ledger([office.warehouse_id]).aggregate(day=Min("counts_on"))["day"]
    if first is None:
        return []
    today = timezone.now().astimezone(DHAKA).date()
    found, at = [], (first.year, first.month)
    while at <= (today.year, today.month):
        found.append(at)
        at = following(*at)
    return found


def _figures(ret: Return, name: str) -> dict[Any, Decimal]:
    return {r.key: getattr(r, name) for s in ret.sections for r in s.rows if getattr(r, name)}


def _differences(ret: Return, mine: dict[Any, Decimal], other: dict[Any, Decimal], what: str) -> list[str]:
    codes = {r.key: f"{s.pool_code} {r.item_code} {r.grade}" for s in ret.sections for r in s.rows}
    return [
        f"{ret.office.key} {ret.start:%Y-%m} {codes.get(key, key)}: "
        f"closing {mine.get(key, 0)}, {what} {other.get(key, 0)}"
        for key in sorted(mine.keys() | other.keys(), key=str)
        if mine.get(key, Decimal(0)) != other.get(key, Decimal(0))
    ]


def problems(office: Office, months: list[tuple[int, int]] | None = None) -> list[str]:
    """One line for each figure that does not agree; an empty list when the returns of the store are sound."""
    found: list[str] = []
    ready: dict[tuple[int, int], Return] = {}

    def month(at: tuple[int, int]) -> Return:
        if at not in ready:
            ready[at] = build_return(office, *at)
        return ready[at]

    for at in months_of(office) if months is None else months:
        ret = month(at)
        closing = _figures(ret, "closing")
        held = inventory.balances_on(inventory.store_ledger([office.warehouse_id]), ret.end)
        ledger = {key[1:]: qty for key, qty in held.items() if qty}
        found += _differences(ret, closing, ledger, "ledger")
        found += _differences(ret, closing, _figures(month(following(*at)), "opening"), "next opening")
        ready.pop(at)
    return found
