# ruff: noqa: E501
"""br_store policy: the switches every store flow asks about (docs/modules/br_store.md, BR domain rule 4). Limits are in
`services_limits.py`, who approves a paper in `rulebook.py`. Nothing here writes."""

from __future__ import annotations

from decimal import Decimal

from apps.br_org.models import Office
from apps.br_org.rules import setting

from .settings_defs import TXN_TYPES as _TXN_NAMES

TXN_TYPES: tuple[str, ...] = tuple(_TXN_NAMES)
INSPECTION_TXN = "transfer_receive"  # the row that holds an office's inspection answer
OVER_LIMIT_CHAIN = "br.chain.over_limit"

# document type -> (chain setting, transaction type whose In-Charge switch decides the first step; None: no In-Charge step).
# The settings page edits these; `rulebook.py` reads them.
CHAINS: dict[str, tuple[str, str | None]] = {
    "stock_in": ("br.chain.stock_in", "direct_in"),
    "opening": ("br.chain.opening", "opening"),
    "damage": ("br.chain.damage", "damage"),
    "pool_move": ("br.chain.pool_move", "pool_move"),
    "audit_adj": ("br.chain.audit_adj", "audit_adj"),
    "over_limit": (OVER_LIMIT_CHAIN, None),
    "reversal": ("br.chain.reversal", None),
}


def incharge_required(office: Office, txn: str) -> bool:
    """Does `txn` need Store In-Charge approval at this office? `br.enforce.incharge_<txn>`, its own value first."""
    if txn not in TXN_TYPES:
        raise ValueError(f"unknown transaction type {txn}")
    return bool(setting(f"br.enforce.incharge_{txn}", office))


def inspection_required(office: Office, value: Decimal | int | None = None) -> bool:
    """Is a received transfer inspected at this office? `br.enforce.inspection_transfer`, its own value first. When on,
    only transfers above `br.inspection.min_value` (0: every transfer); an unknown value is inspected."""
    if not setting("br.enforce.inspection_transfer", office):
        return False
    minimum = Decimal(int(setting("br.inspection.min_value", office)))
    return value is None or minimum <= 0 or Decimal(value) > minimum
