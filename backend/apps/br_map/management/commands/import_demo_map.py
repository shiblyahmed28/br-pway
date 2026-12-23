"""Load the demo network (docs/data/stations-demo.json) for places without OSM data: `import_demo_map`."""

from django.core.management.base import BaseCommand

from apps.br_map import services


class Command(BaseCommand):
    help = "Import the demo stations and lines (straight segments). Safe to run again."

    def handle(self, *args, **options):  # type: ignore[no-untyped-def]
        report = services.import_demo_map()
        self.stdout.write(f"demo map imported: {report.as_dict()}")
