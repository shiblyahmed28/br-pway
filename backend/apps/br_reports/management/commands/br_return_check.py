"""`manage.py br_return_check [--office KEY] [--month YYYY-MM]`: do the monthly returns add up? Exit code 1 if not."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.br_org.models import Office
from apps.br_reports import services_balance


class Command(BaseCommand):
    help = "Compare every row of the B.R.E/1730 returns with the ledger and with the next month."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--office", default="", help="One store, e.g. SSAE/WAY-CML. Default: every store.")
        parser.add_argument("--month", default="", help="One month, YYYY-MM. Default: every month with stock.")

    def handle(self, *args: Any, **options: Any) -> None:
        months = None
        if options["month"]:
            try:
                day = datetime.strptime(options["month"], "%Y-%m")
            except ValueError:
                raise CommandError("--month must be YYYY-MM.") from None
            months = [(day.year, day.month)]
        stores = Office.objects.filter(warehouse__isnull=False).select_related("organization").order_by("key")
        if options["office"]:
            stores = stores.filter(key=options["office"])
        if not stores:
            raise CommandError("No such store.")
        found, checked = [], 0
        for office in stores:
            todo = services_balance.months_of(office) if months is None else months
            checked += len(todo)
            found += services_balance.problems(office, todo)
        for line in found:
            self.stderr.write(line)
        if found:
            raise CommandError(f"{len(found)} figure(s) of the returns do not agree.")
        self.stdout.write(f"Returns verified: {len(stores)} store(s), {checked} month(s).")
