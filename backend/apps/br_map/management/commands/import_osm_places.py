"""Import level crossings and rail bridges: `import_osm_places --file places.json` (an Overpass answer or GeoJSON).
Data under ODbL: the attribution "© OpenStreetMap contributors" stays on the map. Query: docs/modules/br_map.md."""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.br_map import services_places


class Command(BaseCommand):
    help = "Import level crossings and rail bridges beside the mapped lines from an OSM file. Safe to run again."

    def add_arguments(self, parser):
        parser.add_argument("--file", required=True, help="Overpass JSON (`out geom`) or GeoJSON")

    def handle(self, *args, **options):
        path = Path(options["file"])
        if not path.is_file():
            raise CommandError(f"{path} is not a file")
        self.stdout.write(f"OSM places imported: {services_places.import_osm_places(path).as_dict()}")
