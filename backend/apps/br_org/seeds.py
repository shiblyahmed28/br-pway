"""br_org demo seed steps (0.4 framework). 1.2 adds the offices."""

from .models import OfficeLevel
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
