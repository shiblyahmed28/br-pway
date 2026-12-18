"""`manage.py ledger_verify`: rebuild the balances from the movements and compare. Exit code 1 on any difference."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.inventory import selectors


class Command(BaseCommand):
    help = "Compare every inventory balance with the sum of its movements."

    def handle(self, *args: Any, **options: Any) -> None:
        mismatches = selectors.ledger_mismatches()
        for row in mismatches:
            self.stderr.write(
                f"organization={row.organization_id} warehouse={row.warehouse_id} location={row.location_id} "
                f"item={row.item_id} lot={row.lot_id} unit={row.unit_id} status={row.status_id}: "
                f"movements={row.expected} balance={row.on_hand}"
            )
        if mismatches:
            raise CommandError(f"{len(mismatches)} balance(s) differ from the ledger.")
        self.stdout.write("Ledger verified: every balance equals the sum of its movements.")
