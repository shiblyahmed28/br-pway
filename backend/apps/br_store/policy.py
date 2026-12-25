# ruff: noqa: E501
"""br_store policy: the questions every store flow asks (docs/modules/br_store.md, BR domain rules 4 and 5).

The decisions are small pure functions (`pick`, `evaluate`, `adjust_chain`) so they can be tested to the last case; the
public functions (`incharge_required`, `inspection_required`, `limit_for`, `check_line`, `chain_for`) only fetch the
rows and call them. Nothing here writes."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from apps.br_org.models import Office
from core.settings_registry import selectors as settings_selectors

from .models import IssueLimit, OfficeEnforcement
from .settings_defs import TXN_TYPES as _TXN_NAMES

TXN_TYPES: tuple[str, ...] = tuple(_TXN_NAMES)
INSPECTION_TXN = "transfer_receive"  # the row that holds an office's inspection answer
OVER_LIMIT_CHAIN = "br.chain.over_limit"

# document type -> (chain setting, transaction type whose In-Charge switch decides the first step; None: no In-Charge step)
CHAINS: dict[str, tuple[str, str | None]] = {
    "opening": ("br.chain.opening", "opening"),
    "damage": ("br.chain.damage", "damage"),
    "audit_adj": ("br.chain.audit_adj", "audit_adj"),
    "over_limit": (OVER_LIMIT_CHAIN, None),
}
INCHARGE = "office_in_charge"
INCHARGE_APPROVE = "br.store.approve"  # who holds it at a store acts as its In-Charge
ZERO = Decimal(0)
COST_UNKNOWN = "cost_unknown"


# ---------------------------------------------------------------- pure decisions
def pick(override: bool | None, default: bool) -> bool:
    """An office's own answer wins; a missing one (None) means the system default."""
    return default if override is None else override


def adjust_chain(chain: Sequence[str], incharge: bool | None) -> list[str]:
    """With Store In-Charge approval on, `office_in_charge` is the first step (added when missing); off, it is dropped.
    `incharge=None`: this document has no In-Charge switch, the chain is kept as set."""
    steps = [c for c in chain if c]
    if incharge is None:
        return steps
    rest = [c for c in steps if c != INCHARGE]
    return [INCHARGE, *rest] if incharge else rest


@dataclass(frozen=True)
class Limit:
    """The numbers of one `IssueLimit` row (what `evaluate` needs)."""

    per_issue_qty: Decimal | None = None
    per_issue_value: Decimal | None = None
    per_month_qty: Decimal | None = None
    per_month_value: Decimal | None = None
    tiers: tuple[tuple[Decimal, str], ...] = ()  # (over_factor, resolver), smallest factor first


@dataclass(frozen=True)
class Used:
    """What the office has already issued this month of the item (or pool)."""

    qty: Decimal = ZERO
    value: Decimal = ZERO


def parse_tiers(raw: Iterable[Mapping[str, Any]] | None) -> tuple[tuple[Decimal, str], ...]:
    tiers = [(Decimal(str(t["over_factor"])), str(t["resolver"])) for t in (raw or [])]
    return tuple(sorted(tiers, key=lambda t: t[0]))


def _ratio(amount: Decimal, limit: Decimal | None) -> Decimal | None:
    """How many times the limit an amount is; None when that measure is not limited. A limit of 0 allows nothing."""
    if limit is None:
        return None
    if limit == 0:
        return Decimal("Infinity") if amount > 0 else ZERO
    return amount / limit


def evaluate(
    limit: Limit | None, qty: Decimal, value: Decimal | None, used: Used = Used(), cost_known: bool = True
) -> dict[str, Any]:
    """`{status: within|over, factor, tier_resolvers, reason}`. The factor is the worst measure's ratio to its limit (the issue
    and the month, quantity and value). A tier applies when the factor is above its `over_factor`, so the chain grows
    as the excess grows: x1.5 gives the first tier, x4 gives both. No limit, or a blank one: within.
    `cost_known=False` under a value limit: over with the reason `cost_unknown`, to the first tier at least (D-BR-078).
    """
    if limit is None:
        return {"status": "within", "factor": ZERO, "tier_resolvers": [], "reason": ""}
    unpriced = not cost_known and (limit.per_issue_value is not None or limit.per_month_value is not None)
    amount_value = value if value is not None else ZERO
    ratios = [
        _ratio(qty, limit.per_issue_qty),
        _ratio(amount_value, limit.per_issue_value) if value is not None else None,
        _ratio(used.qty + qty, limit.per_month_qty),
        _ratio(used.value + amount_value, limit.per_month_value) if value is not None else None,
    ]
    factor = max((r for r in ratios if r is not None), default=ZERO)
    if factor <= 1 and unpriced:  # the value limit cannot be checked, so a person decides
        first = [resolver for _, resolver in limit.tiers[:1]]
        return {"status": "over", "factor": factor, "tier_resolvers": first, "reason": COST_UNKNOWN}
    if factor <= 1:
        return {"status": "within", "factor": factor, "tier_resolvers": [], "reason": ""}
    resolvers: list[str] = []
    for over_factor, resolver in limit.tiers:
        if factor > over_factor and resolver not in resolvers:
            resolvers.append(resolver)
    return {
        "status": "over",
        "factor": factor,
        "tier_resolvers": resolvers,
        "reason": COST_UNKNOWN if unpriced else "limit",
    }


# ---------------------------------------------------------------- fetching
def _override(office: Office, txn: str) -> OfficeEnforcement | None:
    return OfficeEnforcement.objects.filter(office=office, txn_type=txn).first()


def incharge_required(office: Office, txn: str) -> bool:
    """Does `txn` need Store In-Charge approval at this office? Office override, else `br.enforce.incharge_<txn>`."""
    if txn not in TXN_TYPES:
        raise ValueError(f"unknown transaction type {txn}")
    row = _override(office, txn)
    default = bool(settings_selectors.get(f"br.enforce.incharge_{txn}", org=office.organization))
    return pick(row.incharge_required if row else None, default)


def inspection_required(office: Office, value: Decimal | int | None = None) -> bool:
    """Is a received transfer inspected at this office? Office override, else `br.enforce.inspection_transfer`. When
    on, only transfers above `br.inspection.min_value` (0: every transfer); an unknown value is inspected."""
    row = _override(office, INSPECTION_TXN)
    default = bool(settings_selectors.get("br.enforce.inspection_transfer", org=office.organization))
    if not pick(row.inspection_required if row else None, default):
        return False
    minimum = Decimal(int(settings_selectors.get("br.inspection.min_value", org=office.organization)))
    return value is None or minimum <= 0 or Decimal(value) > minimum


def _limit_of(row: IssueLimit) -> Limit:
    return Limit(row.per_issue_qty, row.per_issue_value, row.per_month_qty, row.per_month_value, parse_tiers(row.tiers))


def limit_row(office: Office, item_id: Any, pool_id: Any) -> IssueLimit | None:
    """The limit that governs an item here: the item's own row first, then its pool's row (BR rule 5)."""
    rows = IssueLimit.objects.filter(office=office, is_active=True)
    return rows.filter(item_id=item_id).first() or rows.filter(pool_id=pool_id).first()


def limit_for(office: Office, item: Any, pool: Any) -> Limit | None:
    row = limit_row(office, getattr(item, "pk", item), getattr(pool, "pk", pool))
    return _limit_of(row) if row else None


def check_line(
    office: Office,
    item: Any,
    pool: Any,
    qty: Decimal,
    value: Decimal | None = None,
    month_used: Used = Used(),
    cost_known: bool = True,
) -> dict[str, Any]:
    """`{status, factor, tier_resolvers, reason}` for one document line. A line within its limit is never held back by another
    line (BR rule 5): the caller splits the over lines into a child document."""
    return evaluate(
        limit_for(office, item, pool), Decimal(qty), None if value is None else Decimal(value), month_used, cost_known
    )


def chain_for(doc_type: str, office: Office, *, by_incharge: bool = False) -> list[str]:
    """The approval chain of a document type at an office: the setting `br.chain.<type>`, with `office_in_charge` put
    first or taken out by this office's In-Charge switch. Unknown resolver codes are dropped by the caller's engine.
    `by_incharge`: the Store In-Charge wrote it, which counts as that step's approval, so it is left out (D-BR-088)."""
    key, txn = CHAINS[doc_type]
    chain = [c.strip() for c in str(settings_selectors.get(key, org=office.organization)).split(",") if c.strip()]
    steps = adjust_chain(chain, None if txn is None else incharge_required(office, txn))
    return [c for c in steps if c != INCHARGE] if by_incharge else steps
