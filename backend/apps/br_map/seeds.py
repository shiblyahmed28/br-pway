"""The demo network (docs/data/stations-demo.json). Reference data like the item masters: the step is idempotent,
records nothing for `--reset`, and an OSM import can replace the positions later (`import_osm`)."""

from decimal import Decimal

from apps.br_org import services as org_services
from apps.br_org.demo_cast import cast
from apps.br_org.models import Office
from apps.br_org.seeding import SeedContext, br_seed

from . import services
from .models import Jurisdiction, RailLine

# On the OpenStreetMap lines the nearest-store rule gives Cumilla no part of Akhaura - Laksam - Chattogram, though its
# gangs work there. (On the small demo network it does.)
KM_RANGES = (("L04", "SSAE/WAY-CML", "45.277", "71.300"), ("L04", "SSAE/WAY-LKM", "71.300", "110.807"))


@br_seed(order=85, name="demo_map")
def seed_demo_map(ctx: SeedContext) -> None:
    report = services.import_demo_map()
    ctx.result.created += report.stations_created + report.lines
    if cast().name != "demo":
        return  # the ranges below are Cumilla's; elsewhere the nearest-store rule is right
    organization = org_services.br_organization()
    line = RailLine.objects.filter(organization=organization, code=KM_RANGES[0][0]).first()
    if line is None or Jurisdiction.objects.filter(line=line, office__key=KM_RANGES[0][1]).exists():
        return
    for _, key, km_from, km_to in KM_RANGES:
        office = Office.objects.filter(organization=organization, key=key).first()
        if office is not None:
            Jurisdiction.objects.create(
                organization=organization, line=line, office=office, km_from=Decimal(km_from), km_to=Decimal(km_to),
                auto=False,
            )  # fmt: skip
    services.seed_jurisdictions(organization)  # the automatic ranges make room for them
