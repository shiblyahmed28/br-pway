# ruff: noqa: RUF001  # the section names keep the mockup's en dash
"""br_org demo seed steps (0.4 framework). 1.2 adds the offices."""

import json
import os
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import CommandError

from apps.warehouses.models import Location
from core.accounts import services as accounts
from core.accounts.models import User
from core.rbac import registry as rbac_registry
from core.rbac import services as rbac_services
from core.rbac.models import Role, RoleAssignment

from . import golive, services, services_hrm
from .demo_cast import MATE, Cast, cast
from .models import (
    BrRoleProfile,
    Designation,
    Employee,
    Gang,
    Office,
    OfficeLevel,
    OfficeRoleTemplate,
    OfficeStatus,
    Section,
)
from .phone import normalise_mobile
from .seeding import SeedContext, br_seed

# code, name_bn, name_en, rank, band colour, node colour, is_store. Colours: docs/mockup/theme.html (LV and NC).
LEVELS = (
    ("HQ", "সদর দপ্তর", "Head Quarter", 1, "#E3F4E6", "#0D3B66", False),
    ("ZONE", "প্রধান প্রকৌশলী", "Chief Engineer", 2, "#DDF6F0", "#2F7FC1", False),
    ("DIV", "বিভাগীয় প্রকৌশলী (DEN)", "Divisional Engineer", 3, "#EFF8EE", "#FCD9BD", False),
    ("SUBDIV", "AEN/SAEN", "AEN/SAEN", 4, "#F2F8FD", "#CDEFD8", False),
    ("SSAEWAY", "SSAE/WAY (পি-ওয়ে)", "SSAE/WAY (P-Way)", 5, "#EAF6EC", "#BFE3FA", True),
)


SYSTEM_ADMIN = "br.system"


@br_seed(order=5, name="system_admin")
def seed_system_admin(ctx: SeedContext) -> None:
    """The super admin the later steps act as, when the installation has none yet (D-BR-103). Nobody signs in as this
    person: it has no number and no password. `create_super_admin` makes a real one."""
    if User.objects.filter(is_super_admin=True, is_active=True).exists():
        ctx.result.existing += 1
        return
    accounts.create_super_admin(SYSTEM_ADMIN, f"{SYSTEM_ADMIN}@pway.example", "BR P-Way MMS")
    ctx.result.created += 1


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
    if office.warehouse is not None:
        ctx.record(office.warehouse)
        for location in Location.objects.filter(warehouse=office.warehouse):
            ctx.record(location)
    ctx.record(office)
    _record_roles(ctx, office.role_profiles.select_related("role").order_by("created_at"))


def _record_roles(ctx: SeedContext, profiles: Iterable[BrRoleProfile]) -> None:
    for profile in profiles:
        ctx.record(profile.role)
        ctx.record(profile)


# Map flags: every role sees the map (`br.map.view`); only the admin edits it. Requisition codes (`br.req.*`) arrive
# with the requisition prompts and are added to REQ then. A requester has no office pages (docs/WORKFLOW.md).
_VIEW = ("br.org.view", "br.stock.view", "br.reports.view", "br.pr.view")
_MONITOR = (*_VIEW, "br.reports.schedule", "br.transfer.view")  # read-only transfer list for the monitoring posts
_STORE_WORK = (
    "br.reversal.ask",
    "br.store.issue", "br.store.receive", "br.store.damage", "br.store.pool_move", "br.audit.run", "br.opening.enter",
    "br.items.view",
    "br.transfer.request", "br.transfer.dispatch", "br.transfer.receive",
    "files.attachment.view", "files.attachment.upload",
    "workflow.requisition.create", "workflow.requisition.issue", "br.req.raise_for",
)  # fmt: skip
_REQ_APPROVE = (
    "workflow.requisition.approve", "br.damage.approve", "br.audit.approve", "br.stock_in.approve",
    "br.pool_move.approve", "br.reversal.approve",
)  # fmt: skip
# Core's own transfer permissions are not given to anyone in BR: BR posts those steps as the system actor (D-BR-037).
_TRANSFER_ORDER = ("br.transfer.order", "br.transfer.inspect_approve")
# who approves opens the papers of what they approve, within their own offices
_READ_PAPERS = ("files.attachment.view",)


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
    RoleTemplateSeed(
        "CE", "ZONE", "Chief Engineer", "প্রধান প্রকৌশলী", "HQ",
        (*_MONITOR, "br.transfer.order", "br.pr.approve", "br.issue.approve", "br.acting.manage"),
    ),
    RoleTemplateSeed(
        "ACE", "ZONE", "Additional Chief Engineer", "অতিরিক্ত প্রধান প্রকৌশলী", "HQ",
        (*_MONITOR, "br.transfer.order", "br.pr.approve", "br.issue.approve", "br.acting.manage"),
    ),
    RoleTemplateSeed(
        "DEN", "DIV", "Divisional Engineer", "বিভাগীয় প্রকৌশলী", "DEN",
        (*_MONITOR, *_REQ_APPROVE, "br.pr.approve", "br.pr.close", *_TRANSFER_ORDER, *_READ_PAPERS,
         "br.return.reopen_approve",
         "br.opening.approve",  # used when `br.chain.opening` names the division (D-BR-080)
         "br.issue.approve", "br.reports.schedule_others", "br.acting.manage"),
    ),
    RoleTemplateSeed(
        "AEN", "SUBDIV", "Assistant Engineer", "সহকারী প্রকৌশলী", "SUBDIV",
        (*_MONITOR, *_REQ_APPROVE, "br.pr.approve", *_TRANSFER_ORDER, *_READ_PAPERS, "br.opening.approve",
         "br.issue.approve", "br.acting.manage"),
    ),
    RoleTemplateSeed(
        "SAEN", "SUBDIV", "Senior Assistant Engineer", "জ্যেষ্ঠ সহকারী প্রকৌশলী", "SUBDIV",
        (*_MONITOR, *_REQ_APPROVE, "br.pr.approve", *_TRANSFER_ORDER, *_READ_PAPERS, "br.opening.approve",
         "br.issue.approve", "br.acting.manage"),
    ),
    RoleTemplateSeed(
        "SSAE", "SSAEWAY", "Store In-Charge", "স্টোর ইনচার্জ", "INCHARGE",
        (*_VIEW, *_STORE_WORK, *_REQ_APPROVE, "br.store.approve", "br.opening.approve", "br.return.submit",
         "br.pr.create",  # the In-Charge writes it, not the keeper (docs/WORKFLOW.md)
         "br.return.check",  # only in a store without a keeper (`br_reports/services.py`)
         "br.transfer.inspect"),
        role_type="END_USER", scope="SELF",
    ),
    RoleTemplateSeed(
        "SK", "SSAEWAY", "Store Keeper", "স্টোর কিপার", "KEEPER", (*_VIEW, *_STORE_WORK, "br.return.check"),
        role_type="END_USER", scope="SELF",
    ),
    RoleTemplateSeed(
        "REQ", "SSAEWAY", "Requester", "চাহিদাকারী", "MOBILE",
        ("workflow.requisition.create",),  # stock is a word on the phone, never the stock pages (D-BR-095)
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


# A permission added after the templates were first seeded: `role_templates` only creates what is missing, so this step
# gives the new code to the templates of those posts and to their roles (not to a role the admin changed by hand).
LATER_CODES = (
    ("br.items.view", ("SK", "SSAE")),
    ("br.acting.manage", ("DEN", "AEN", "SAEN", "CE", "ACE")),
    ("br.return.check", ("SSAE",)),
    ("br.transfer.order", ("CE", "ACE")),
)


@br_seed(order=31, name="later_template_codes")
def seed_later_template_codes(ctx: SeedContext) -> None:
    from core.rbac import selectors as rbac_selectors

    for code, posts in LATER_CODES:
        for template in OfficeRoleTemplate.objects.filter(post__in=posts):
            if code not in template.permissions:
                template.permissions = [*template.permissions, code]
                template.save(update_fields=["permissions"])
        profiles = BrRoleProfile.objects.filter(post__in=posts, role__is_customized=False).select_related("role")
        for profile in profiles:
            have = rbac_selectors.role_permission_codes(profile.role)
            if code in have:
                ctx.result.existing += 1
                continue
            services.update_role_profile(profile, actor=None, permissions=[*have, code])
            ctx.result.created += 1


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


@br_seed(order=25, name="live_stores")
def seed_live_stores(ctx: SeedContext) -> None:
    """The stores of the demo are live: they have three months of history. On a real install the Admin turns each one
    live, after the checks (`golive.go_live`)."""
    if not settings.BR_DEMO_MODE:
        return
    for office in Office.objects.filter(level__is_store=True, status=OfficeStatus.PREPARING):
        golive.go_live(office, actor=None, checked=False)
        ctx.result.created += 1


# ---------------------------------------------------------------- mini HRM demo data (1.4)
DESIGNATIONS = (
    ("DG", "মহাপরিচালক", "Director General", "OFFICER"),
    ("ADG", "অতিরিক্ত মহাপরিচালক", "Additional Director General", "OFFICER"),
    ("CE", "প্রধান প্রকৌশলী", "Chief Engineer", "OFFICER"),
    ("ACE", "অতিরিক্ত প্রধান প্রকৌশলী", "Additional Chief Engineer", "OFFICER"),
    ("DEN", "বিভাগীয় প্রকৌশলী", "Divisional Engineer", "OFFICER"),
    ("SAEN", "জ্যেষ্ঠ সহকারী প্রকৌশলী", "Senior Assistant Engineer", "OFFICER"),
    ("AEN", "সহকারী প্রকৌশলী", "Assistant Engineer", "OFFICER"),
    ("SSAE/WAY", "উপ-সহকারী প্রকৌশলী (পি-ওয়ে)", "SSAE/Way", "OFFICER"),
    ("SAE/WAY", "সহকারী প্রকৌশলী (পি-ওয়ে)", "SAE/Way", "OFFICER"),
    ("UDA", "উচ্চমান সহকারী", "Upper Division Assistant", "OTHER"),
    ("OPERATOR", "কম্পিউটার অপারেটর", "Computer Operator", "OPERATOR"),
    ("MATE", "মেট", "Mate", "MATE"),
    ("KEYMAN", "কি-ম্যান", "Keyman", "KEYMAN"),
    ("WAYMAN", "ওয়েম্যান", "Wayman", "WAYMAN"),
)

# office key, section names (bn, en), km from, km to. Km values: the mockup writes "298/1"; read as 298.1.
CUMILLA_SECTIONS = (
    ("লাকসাম – কুমিল্লা", "Laksam – Cumilla", "298.1", "305.4"),
    ("কুমিল্লা – ময়নামতি", "Cumilla – Mainamati", "305.4", "313.1"),
)
# gang number, section index, km from, km to (headcounts: 1 mate, 1 keyman, N waymen) from the mockup.
CUMILLA_GANGS = (
    ("74", 0, "298.1", "301.9", 9),
    ("75", 0, "301.9", "305.4", 9),
    ("76", 1, "305.4", "309.2", 10),
    ("77", 1, "309.2", "313.1", 12),
)

# username, role codes, designation, office, name_en, name_bn, mobile, gang. Fictional names (mockup and demo only).
DEMO_PEOPLE = (
    ("br.admin", ("BR-ADMIN",), "UDA", "HQ", "System Admin", "সিস্টেম অ্যাডমিন", "01700000001", None),
    (
        "adg.infra",
        ("ADG-INFRA-HQ",),
        "ADG",
        "HQ",
        "ADG Infrastructure",
        "অতিরিক্ত মহাপরিচালক (অবকাঠামো)",
        "01700000002",
        None,
    ),
    ("ce.east", ("CE-E",), "CE", "CE-E", "Engr. Nasir Uddin", "প্রকৌ. নাসির উদ্দিন", "01711000555", None),
    ("den1.ctg", ("DEN1-CTG",), "DEN", "DEN1-CTG", "Engr. A K M Zahid", "প্রকৌ. এ কে এম জাহিদ", "01711000990", None),
    ("aen.cml", ("AEN-CML",), "AEN", "SUBDIV-CML", "Engr. Tanvir Ahmed", "প্রকৌ. তানভীর আহমেদ", "01715000789", None),
    (
        "saen.cml",
        ("SAEN-CML",),
        "SAEN",
        "SUBDIV-CML",
        "Engr. Mahmuda Khatun",
        "প্রকৌ. মাহমুদা খাতুন",
        "01713000332",
        None,
    ),
    (
        "ssae.cml",
        ("SSAE-CML",),
        "SSAE/WAY",
        "SSAE/WAY-CML",
        "Md. Rafiqul Islam",
        "মোঃ রফিকুল ইসলাম",
        "01711000121",
        None,
    ),
    ("sk.cml", ("SK-CML",), "OPERATOR", "SSAE/WAY-CML", "Shahana Parvin", "শাহানা পারভীন", "01819000456", None),
    (
        "ssae.lkm",
        ("SSAE-LKM",),
        "SSAE/WAY",
        "SSAE/WAY-LKM",
        "Md. Abdur Rahman",
        "মোঃ আব্দুর রহমান",
        "01711000122",
        None,
    ),
    ("sk.lkm", ("SK-LKM",), "OPERATOR", "SSAE/WAY-LKM", "Nasrin Akter", "নাসরিন আক্তার", "01819000457", None),
    (MATE, ("REQ-CML",), "MATE", "SSAE/WAY-CML", "Abdul Karim", "আব্দুল করিম", MATE, "74"),
)


# The browser tests play the same people at Rajbari and Kushtia, and have a keeper and an In-Charge at Kashiani.
_E2E_OFFICES = (
    ("SSAE/WAY-CML", "SSAE/WAY-RB"), ("SSAE/WAY-LKM", "SSAE/WAY-KST"), ("SUBDIV-CML", "SUBDIV-RB"),
    ("DEN1-CTG", "DEN1-PEY"), ("CE-E", "CE-W"), ("CML", "RB"), ("LKM", "KST"),
)  # fmt: skip
_E2E_USERS = (("ce.east", "ce.west"), (".cml", ".rb"), (".lkm", ".kst"), (".ctg", ".pey"))
_KASHIANI = (
    ("ssae.ksni", ("SSAE-KSNI",), "SSAE/WAY", "SSAE/WAY-KSNI", "Md. Selim Reza", "মোঃ সেলিম রেজা", "01711000123", None),
    ("sk.ksni", ("SK-KSNI",), "OPERATOR", "SSAE/WAY-KSNI", "Rokeya Begum", "রোকেয়া বেগম", "01819000458", None),
)


def _renamed(text: str, pairs: tuple[tuple[str, str], ...]) -> str:
    for old, new in pairs:
        if old in text:
            return text.replace(old, new)
    return text


def demo_people(who: Cast) -> tuple[Any, ...]:
    if who.name != "e2e":
        return DEMO_PEOPLE
    moved = tuple(
        (
            _renamed(user, _E2E_USERS),
            tuple(_renamed(role, _E2E_OFFICES) for role in roles),
            post,
            _renamed(office, _E2E_OFFICES),
            *rest,
        )
        for user, roles, post, office, *rest in DEMO_PEOPLE
    )
    return (*moved, *_KASHIANI)


def demo_gangs(who: Cast) -> dict[str, tuple[Any, Any]]:
    """Office code -> (its sections, its gangs)."""
    if who.name == "demo":
        return {who.main: (CUMILLA_SECTIONS, CUMILLA_GANGS)}
    one = (("প্রধান লাইন", "Main line", "298.1", "305.4"),)
    return {
        code: (one, ((number, 0, "298.1", "301.9", 9),))
        for code, number in ((who.main, "74"), (who.helper, "81"), ("KSNI", "91"))
    }


_DEV_DEMO_PASSWORD = "Demo@BR-12345"  # noqa: S105  # demo-only, published in docs/MANUALS.md


def demo_password() -> str:
    """The demo users' password (docs/MANUALS.md). Outside development it must come from SEED_DEMO_PASSWORD, so a public
    demo never ships with the published one by accident."""
    from_env = os.environ.get("SEED_DEMO_PASSWORD", "")
    if from_env:
        return from_env
    if settings.DEBUG:
        return _DEV_DEMO_PASSWORD
    raise CommandError("DEBUG is off: set SEED_DEMO_PASSWORD in .env to choose the password of the demo users.")


@br_seed(order=40, name="designations")
def seed_designations(ctx: SeedContext) -> None:
    organization = services.br_organization()
    for sort, (code, name_bn, name_en, staff_type) in enumerate(DESIGNATIONS):
        ctx.get_or_create(
            Designation, organization=organization, code=code,
            defaults={"name_bn": name_bn, "name_en": name_en, "staff_type": staff_type, "sort": sort},
        )  # fmt: skip


@br_seed(order=50, name="sections_gangs")
def seed_sections_gangs(ctx: SeedContext) -> None:
    """The Cumilla sections and gangs 74 to 77 (the Daily Note, as drawn in the mockup), or those of the cast."""
    organization = services.br_organization()
    for code, (sections, gangs) in demo_gangs(cast()).items():
        office = Office.objects.get(organization=organization, key=cast().store(code))
        _gangs_of(ctx, office, sections, gangs)


def _gangs_of(ctx: SeedContext, office: Office, spec: Any, gangs: Any) -> None:
    organization = office.organization
    sections = []
    for name_bn, name_en, km_from, km_to in spec:
        section, _ = ctx.get_or_create(
            Section, organization=organization, office=office, name_en=name_en,
            defaults={"name_bn": name_bn, "km_from": Decimal(km_from), "km_to": Decimal(km_to)},
        )  # fmt: skip
        sections.append(section)
    for number, index, km_from, km_to, waymen in gangs:
        ctx.get_or_create(
            Gang, organization=organization, office=office, number=number,
            defaults={"section": sections[index], "km_from": Decimal(km_from), "km_to": Decimal(km_to),
                      "mate_count": 1, "keyman_count": 1, "wayman_count": waymen},
        )  # fmt: skip


@br_seed(order=55, name="admin_role")
def seed_admin_role(ctx: SeedContext) -> None:
    _ensure_admin_role(ctx, services.br_organization())


@br_seed(order=60, name="demo_users")
def seed_demo_users(ctx: SeedContext) -> None:
    """The demo people of docs/MANUALS.md with their logins and roles. Each gets the demo password directly (demo only);
    real people choose their own. Needs a super admin to act as (core's `make seed` makes one)."""
    organization = services.br_organization()
    password = demo_password()
    admin_role = _ensure_admin_role(ctx, organization)
    for username, role_codes, designation, office_key, name_en, name_bn, mobile, gang_no in demo_people(cast()):
        office = Office.objects.get(organization=organization, key=office_key)
        employee, _ = ctx.get_or_create(
            Employee, organization=organization, mobile=normalise_mobile(mobile),
            defaults={
                "name_en": name_en, "name_bn": name_bn, "office": office,
                "designation": Designation.objects.get(organization=organization, code=designation),
                "gang": Gang.objects.filter(office=office, number=gang_no).first() if gang_no else None,
                "staff_type": Designation.objects.get(organization=organization, code=designation).staff_type,
                "email": None if username.isdigit() else f"{username}@pway.example",  # Mailpit catches it
                "otp_channel_pref": "sms" if username.isdigit() else "email",
            },
        )  # fmt: skip
        if employee.user is not None:  # an earlier seed: the demo password works again, whatever was tried
            services_hrm.set_demo_password(employee.user, password)
            continue
        profiles = list(BrRoleProfile.objects.filter(role__code__in=role_codes).select_related("role", "office"))
        extra = [admin_role] if "BR-ADMIN" in role_codes else []
        result = services_hrm.create_login(
            employee, profiles, extra_roles=extra, demo_password=password, username=username
        )
        for assignment in RoleAssignment.objects.filter(user=result.user, role__organization=organization):
            ctx.record(assignment)


def _ensure_admin_role(ctx: SeedContext, organization: Any) -> Role:
    """The System Admin role: every registered permission, the whole organization (the screens of 1.5 and later)."""
    role = Role.objects.filter(organization=organization, code="BR-ADMIN").first()
    if role is not None:
        ctx.result.existing += 1
        return role
    role = rbac_services.create_role(
        None, organization,
        {"code": "BR-ADMIN", "name_en": "System Admin", "name_bn": "সিস্টেম অ্যাডমিন",
         "permissions": sorted(rbac_registry.codes()), "default_scope_type": "ORGANIZATION"},
    )  # fmt: skip
    ctx.record(role)
    ctx.result.created += 1
    return role
