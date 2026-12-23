"""Import an OpenStreetMap export: `import_osm --file railways.geojson [--stations stations.geojson]`.

Source: HDX 'Bangladesh Railways (OpenStreetMap Export)' or Geofabrik; data under ODbL, so the attribution
"© OpenStreetMap contributors" stays on the map. Lines come from `docs/data/lines-define.json`."""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.br_map import services


class Command(BaseCommand):
    help = "Import railway ways and stations from an OSM GeoJSON export. Safe to run again."

    def add_arguments(self, parser):  # type: ignore[no-untyped-def]
        parser.add_argument("--file", required=True, help="GeoJSON with railway=rail ways (and stations)")
        parser.add_argument("--stations", help="a separate GeoJSON with railway=station points")
        parser.add_argument("--lines", default=str(services.LINES_FILE), help="line definitions (station sequences)")

    def handle(self, *args, **options):  # type: ignore[no-untyped-def]
        for key in ("file", "stations", "lines"):
            if options[key] and not Path(options[key]).is_file():
                raise CommandError(f"{options[key]} is not a file")
        report = services.import_osm(
            Path(options["file"]), Path(options["stations"]) if options["stations"] else None, Path(options["lines"])
        )
        self.stdout.write(f"OSM imported: {report.as_dict()}")
        for name in report.unmatched_osm:
            self.stdout.write(f"  unmatched OSM station: {name}")
        for code in report.unmatched_codes:
            self.stdout.write(f"  line definition names an unknown station: {code}")
