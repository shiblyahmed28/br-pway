from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.br_org import demo_cast, seeding, seeding_clear, services


class Command(BaseCommand):
    help = (
        "BR demo data. Runs br_setup, then every registered seed step in order (idempotent). "
        "--only NAME runs one step. --reset deletes only what the seed created (demo installs only). "
        "--fresh first clears all stock movements, documents and messages of the BR organisation, keeps offices, "
        "people, items and the map, and tells the demo story again (demo installs only). "
        "--profile e2e tells a small story for the browser tests (three stores, 30 items, two months)."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--only", metavar="NAME", help="run (or reset) a single step")
        parser.add_argument("--reset", action="store_true", help="delete the demo rows this seed created, then stop")
        parser.add_argument("--fresh", action="store_true", help="clear the business records, then seed again")

        parser.add_argument("--profile", choices=sorted(demo_cast.PROFILES), default=demo_cast.DEMO.name)

    def handle(self, *args: Any, **options: Any) -> None:
        only = options["only"]
        previous = demo_cast.cast().name
        demo_cast.use(options["profile"])
        try:
            self._seed(only, options)
        finally:
            demo_cast.use(previous)

    def _seed(self, only: str | None, options: dict[str, Any]) -> None:
        try:
            if options["fresh"]:
                if only or options["reset"]:
                    raise CommandError("--fresh stands alone: it clears and seeds everything.")
                for name, count in seeding_clear.clear_business_data().items():
                    self.stdout.write(f"cleared {name}: {count} rows")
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
                self.stdout.write(
                    f"seed {result.name}: created {result.created}, already there {result.existing} "
                    f"({result.seconds:.1f} s)"
                )
        except seeding.SeedError as error:
            raise CommandError(str(error)) from error
