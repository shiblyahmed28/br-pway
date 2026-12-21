import json
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.br_org import services


class Command(BaseCommand):
    help = (
        "Load offices from an organogram JSON file (same format as docs/data/organogram-v7.json). Creates missing "
        "offices with their org units and warehouses, updates names, status and station of existing ones, and moves "
        "an office whose parent changed. Safe to run again. --dry-run prints the result and saves nothing."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--file", required=True, help="path of the JSON file")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            with open(options["file"], encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError) as error:
            raise CommandError(f"Cannot read {options['file']}: {error}") from error
        try:
            with transaction.atomic():
                report = services.import_organogram(data)
                if options["dry_run"]:
                    transaction.set_rollback(True)
        except (services.OrganogramError, services.ValidationFailed, KeyError) as error:
            raise CommandError(f"Not loaded: {error}") from error
        levels = ", ".join(f"{k} {v}" for k, v in report.by_level.items())
        self.stdout.write(
            f"offices: {report.created} created, {report.updated} updated, {report.unchanged} unchanged ({levels})"
        )
        if options["dry_run"]:
            self.stdout.write("dry run: nothing was saved")
