"""Statuses and adjustment reasons of every active organization (5.1). Idempotent: `ensure_defaults` finds rows by
code and never overwrites them. Nothing here posts stock: opening stock for the demo comes with 6.1, through the
posting service (invariant 7)."""

from __future__ import annotations

from core.common.seeding import SeedContext, SeedResult, seeder
from core.organizations import selectors as organizations

from .models import AdjustmentReason, InventoryStatus
from .services import defaults


def _reset(ctx: SeedContext) -> int:
    removed = 0
    for organization in organizations.active_organizations():
        # FUTURE(6.1): once the demo posts opening stock, the ledger rows that name a status block this: a reset
        # of the inventory data has to be a reset of the whole demo database then.
        removed += AdjustmentReason.objects.for_org(organization).delete()[0]
        removed += InventoryStatus.objects.for_org(organization).delete()[0]
    return removed


@seeder("inventory", order=39, reset=_reset)
def seed_inventory(ctx: SeedContext) -> SeedResult:
    created = existing = 0
    for organization in organizations.active_organizations():
        new = defaults.ensure_defaults(organization)
        created += new
        existing += len(defaults.SYSTEM_STATUSES) + len(defaults.SYSTEM_REASONS) - new
    return SeedResult(created=created, existing=existing)
