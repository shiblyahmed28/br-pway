"""Fill the dashboard snapshots for past months (seeded or imported history): `br_dash_backfill [--months N]`."""

from django.core.management.base import BaseCommand

from apps.br_dash import services


class Command(BaseCommand):
    help = "Backfill the daily dashboard snapshots (receipts and issues every day, the full state at month ends)."

    def add_arguments(self, parser):  # type: ignore[no-untyped-def]
        parser.add_argument("--months", type=int, default=12)
        parser.add_argument("--rebuild", action="store_true", help="redo days that already have a row")

    def handle(self, *args, **options):  # type: ignore[no-untyped-def]
        written = services.backfill(options["months"], force=options["rebuild"])
        self.stdout.write(f"{written} snapshot rows written")
