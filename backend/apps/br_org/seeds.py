"""br_org demo seed steps (0.4 framework). 1.2 adds the offices."""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from apps.warehouses.models import Location

from . import services
from .models import BrRoleProfile, Office, OfficeLevel, OfficeRoleTemplate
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
    """Record every row `create_office` made, in the order they were made: `--reset` deletes newest first, and the
    office points at its org unit and warehouse (which point at the locations), and each role profile points at the
    office and its core role."""
    ctx.record(office.org_unit)
    if office.warehouse_id is not None:
        ctx.record(office.warehouse)
        for location in Location.objects.filter(warehouse_id=office.warehouse_id):
            ctx.record(location)
    ctx.record(office)
    _record_roles(ctx, office.role_profiles.select_related("role").order_by("created_at"))


def _record_roles(ctx: SeedContext, profiles: Iterable[BrRoleProfile]) -> None:
    for profile in profiles:
        ctx.record(profile.role)
        ctx.record(profile)


# Map flags: every role sees the map (`br.map.view`); only the admin edits it. Requisition codes (`br.req.*`) arrive
# with the requisition prompts and are added to REQ then (TBD (ask): what a requester holds in the office app).
_VIEW = ("br.org.view", "br.stock.view", "br.reports.view", "br.pr.view")
_MONITOR = (*_VIEW, "br.reports.schedule")
_STORE_WORK = (
    "br.store.issue", "br.store.receive", "br.store.damage", "br.store.pool_move", "br.opening.enter",
    "br.pr.create", "br.transfer.request", "br.transfer.dispatch", "br.transfer.receive",
)  # fmt: skip


@dataclass(frozen=True)
class RoleTemplateSeed:
    post: str
    level: str
    name_en: str
    name_bn: str
    dashboard: str
    codes: tuple[str, ...]
    role_type: str = "MONITORING"
    scope: str = "SUBTREE"
    own_records_only: bool = False


ROLE_TEMPLATES = (
    RoleTemplateSeed("DG", "HQ", "Director General", "মহাপরিচালক", "HQ", _MONITOR),
    RoleTemplateSeed("ADG-INFRA", "HQ", "ADG (Infrastructure)", "অতিরিক্ত মহাপরিচালক (অবকাঠামো)", "HQ", _MONITOR),
    RoleTemplateSeed("CE", "ZONE", "Chief Engineer", "প্রধান প্রকৌশলী", "HQ", (*_MONITOR, "br.pr.approve")),
    RoleTemplateSeed(
        "ACE", "ZONE", "Additional Chief Engineer", "অতিরিক্ত প্রধান প্রকৌশলী", "HQ", (*_MONITOR, "br.pr.approve")
    ),
    RoleTemplateSeed(
        "DEN", "DIV", "Divisional Engineer", "বিভাগীয় প্রকৌশলী", "DEN",
        (*_MONITOR, "br.pr.approve", "br.transfer.order", "br.return.reopen_approve"),
    ),
    RoleTemplateSeed(
        "AEN", "SUBDIV", "Assistant Engineer", "সহকারী প্রকৌশলী", "SUBDIV",
        (*_MONITOR, "br.pr.approve", "br.transfer.order", "br.opening.approve"),
    ),
    RoleTemplateSeed(
        "SAEN", "SUBDIV", "Senior Assistant Engineer", "জ্যেষ্ঠ সহকারী প্রকৌশলী", "SUBDIV",
        (*_MONITOR, "br.pr.approve", "br.transfer.order", "br.opening.approve"),
    ),
    RoleTemplateSeed(
        "SSAE", "SSAEWAY", "Store In-Charge", "স্টোর ইনচার্জ", "INCHARGE",
        (*_VIEW, *_STORE_WORK, "br.store.approve", "br.opening.approve", "br.return.submit", "br.transfer.inspect"),
        role_type="END_USER", scope="SELF",
    ),
    RoleTemplateSeed(
        "SK", "SSAEWAY", "Store Keeper", "স্টোর কিপার", "KEEPER", (*_VIEW, *_STORE_WORK, "br.return.check"),
        role_type="END_USER", scope="SELF",
    ),
    RoleTemplateSeed(
        "REQ", "SSAEWAY", "Requester", "চাহিদাকারী", "MOBILE", ("br.stock.view",),
        role_type="END_USER", scope="SELF", own_records_only=True,
    ),
)  # fmt: skip


@br_seed(order=15, name="role_templates")
def seed_role_templates(ctx: SeedContext) -> None:
    """The role templates of each office level, which `create_office` makes roles from (editable afterwards)."""
    levels = {level.code: level for level in OfficeLevel.objects.all()}
    for sort, t in enumerate(ROLE_TEMPLATES):
        ctx.get_or_create(
            OfficeRoleTemplate, level=levels[t.level], post=t.post,
            defaults={"name_en": t.name_en, "name_bn": t.name_bn, "role_type": t.role_type,
                      "dashboard_type": t.dashboard, "scope_mode": t.scope, "auto_include": True,
                      "own_records_only": t.own_records_only, "map_view": True, "map_edit": False,
                      "permissions": list(t.codes), "sort": sort},
        )  # fmt: skip


@br_seed(order=30, name="office_roles")
def seed_office_roles(ctx: SeedContext) -> None:
    """Give offices that were made before their level had templates the roles of those templates (the retro-fit)."""
    created = services.create_missing_office_roles(services.br_organization())
    ctx.result.created += len(created)
    _record_roles(ctx, created)


@br_seed(order=20, name="organogram")
def seed_organogram(ctx: SeedContext) -> None:
    """HQ, 2 zones, 10 DEN, 21 sub-division offices and 49 SSAE/WAY with their warehouses (organogram v7)."""
    report = services.import_organogram(load_organogram_file(), on_created=lambda office: _record_office(ctx, office))
    ctx.result.created += report.created
    ctx.result.existing += report.unchanged + report.updated
