from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.br_org import seeding, services


class Command(BaseCommand):
    help = (
        "BR demo data. Runs br_setup, then every registered seed step in order (idempotent). "
        "--only NAME runs one step. --reset deletes only what the seed created (demo installs only)."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--only", metavar="NAME", help="run (or reset) a single step")
        parser.add_argument("--reset", action="store_true", help="delete the demo rows this seed created, then stop")

    def handle(self, *args: Any, **options: Any) -> None:
        only = options["only"]
        try:
            if options["reset"]:
                deleted = seeding.reset(only)
                for name, count in deleted.items():
                    self.stdout.write(f"reset {name}: {count} rows")
                self.stdout.write(f"reset done: {sum(deleted.values())} rows")
                return
            with transaction.atomic():
                report = services.apply_br_defaults()
            for line in services.describe(report):
                self.stdout.write(line)
            for result in seeding.run(only):
                self.stdout.write(f"seed {result.name}: created {result.created}, already there {result.existing}")
        except seeding.SeedError as error:
            raise CommandError(str(error)) from error
