"""br_org demo seed steps (0.4 framework). 1.2 adds the offices."""

import json
from pathlib import Path

from apps.warehouses.models import Location

from . import services
from .models import Office, OfficeLevel
from .seeding import SeedContext, br_seed

# code, name_bn, name_en, rank, band colour, node colour, is_store. Colours: docs/mockup/theme.html (LV and NC).
LEVELS = (
    ("HQ", "সদর দপ্তর", "Head Quarter", 1, "#E3F4E6", "#0D3B66", False),
    ("ZONE", "প্রধান প্রকৌশলী", "Chief Engineer", 2, "#DDF6F0", "#2F7FC1", False),
    ("DIV", "বিভাগীয় প্রকৌশলী (DEN)", "Divisional Engineer", 3, "#EFF8EE", "#FCD9BD", False),
    ("SUBDIV", "AEN/SAEN", "AEN/SAEN", 4, "#F2F8FD", "#CDEFD8", False),
    ("SSAEWAY", "SSAE/WAY (পি-ওয়ে)", "SSAE/WAY (P-Way)", 5, "#EAF6EC", "#BFE3FA", True),
)


@br_seed(order=10, name="levels")
def seed_levels(ctx: SeedContext) -> None:
    for code, name_bn, name_en, rank, band, node, is_store in LEVELS:
        ctx.get_or_create(
            OfficeLevel, code=code,
            defaults={"name_bn": name_bn, "name_en": name_en, "rank": rank, "band_color": band,
                      "node_color": node, "is_store": is_store},
        )  # fmt: skip


DATA_DIR = (
    Path(__file__).resolve().parent / "data"
)  # a copy of docs/data/ (`make sync-br-data`; a test keeps them equal)


def load_organogram_file(path: Path | None = None) -> dict:
    with (path or DATA_DIR / "organogram-v7.json").open(encoding="utf-8") as handle:
        return json.load(handle)


def _record_office(ctx: SeedContext, office: Office) -> None:
    """Record every row `create_office` made, parents last: `--reset` deletes newest first, and the office points at
    its org unit and warehouse, which point at the locations."""
    ctx.record(office.org_unit)
    if office.warehouse_id is not None:
        ctx.record(office.warehouse)
        for location in Location.objects.filter(warehouse_id=office.warehouse_id):
            ctx.record(location)
    ctx.record(office)


@br_seed(order=20, name="organogram")
def seed_organogram(ctx: SeedContext) -> None:
    """HQ, 2 zones, 10 DEN, 21 sub-division offices and 49 SSAE/WAY with their warehouses (organogram v7)."""
    report = services.import_organogram(load_organogram_file(), on_created=lambda office: _record_office(ctx, office))
    ctx.result.created += report.created
    ctx.result.existing += report.unchanged + report.updated
