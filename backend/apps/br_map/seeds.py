"""The demo network (docs/data/stations-demo.json). Reference data like the item masters: the step is idempotent,
records nothing for `--reset`, and an OSM import can replace the positions later (`import_osm`)."""

from apps.br_org.seeding import SeedContext, br_seed

from . import services


@br_seed(order=85, name="demo_map")
def seed_demo_map(ctx: SeedContext) -> None:
    report = services.import_demo_map()
    ctx.result.created += report.stations_created + report.lines
