"""br_org: business logic (writes). Views and serializers stay thin."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from django.core.exceptions import ImproperlyConfigured
from django.db import transaction

from apps.warehouses import services as warehouse_services
from apps.warehouses.models import OperationalStatus, WarehouseType
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import ConflictError, ValidationFailed
from core.organizations import services as org_services
from core.organizations.models import Organization, OrgUnitType
from core.rbac import registry as permission_registry
from core.rbac import selectors as rbac_selectors
from core.rbac import services as rbac_services
from core.rbac.models import ScopeType
from core.settings_registry import registry as settings_registry
from core.settings_registry import services as settings_services
from core.settings_registry.models import FeatureFlag, SettingValue, TerminologyOverride
from core.settings_registry.registry import Level

from . import br_profile, selectors, settings_index
from .models import (
    BrRoleProfile,
    DashboardType,
    Office,
    OfficeLevel,
    OfficeRoleTemplate,
    OfficeStatus,
    RoleType,
    ScopeMode,
)

CREATED, UNCHANGED, CONFLICT = "created", "unchanged", "conflict"
TERM_FIELDS = ("key", "text_en", "text_bn", "is_active")


@dataclass(frozen=True)
class SetupItem:
    area: str
    name: str
    status: str  # CREATED | UNCHANGED | CONFLICT
    detail: str = ""


@dataclass
class SetupReport:
    items: list[SetupItem] = field(default_factory=list)

    def add(self, area: str, name: str, status: str, detail: str = "") -> None:
        self.items.append(SetupItem(area, name, status, detail))

    @property
    def changes(self) -> int:
        return sum(1 for i in self.items if i.status == CREATED)

    @property
    def conflicts(self) -> list[SetupItem]:
        return [i for i in self.items if i.status == CONFLICT]

    @property
    def unchanged(self) -> int:
        return sum(1 for i in self.items if i.status == UNCHANGED)


def registry_problems() -> list[str]:
    """Keys and codes of the module docs (`settings_index`) that are not registered with both labels."""
    problems = []
    for key in settings_index.SETTING_KEYS:
        if not settings_registry.is_registered(key):
            problems.append(f"setting {key}: not registered")
            continue
        definition = settings_registry.definition(key)
        if not definition.name_en.strip() or not definition.name_bn.strip():
            problems.append(f"setting {key}: missing English or Bangla label")
    registered = {d.code: d for _module, d in permission_registry.definitions()}
    for code in settings_index.PERMISSION_CODES:
        if code not in registered:
            problems.append(f"permission {code}: not registered")
        elif not registered[code].name_en.strip() or not registered[code].name_bn.strip():
            problems.append(f"permission {code}: missing English or Bangla name")
    for module_key in br_profile.MODULES_OFF:
        if not settings_registry.is_module(module_key):
            problems.append(f"module flag {module_key}: not registered by core")
    return problems


def _organization(report: SetupReport) -> Organization:
    organization = Organization.objects.filter(code=br_profile.ORG_CODE).first()
    if organization is None:
        organization = org_services.create_organization(None, {"code": br_profile.ORG_CODE, **br_profile.ORG_FIELDS})
        report.add("organization", br_profile.ORG_CODE, CREATED)
        return organization
    for name, wanted in br_profile.ORG_FIELDS.items():
        have = getattr(organization, name)
        if have == wanted:
            report.add("organization", name, UNCHANGED)
        else:
            report.add("organization", name, CONFLICT, f"has {have!r}, BR default is {wanted!r}")
    return organization


def _terminology(organization: Organization, report: SetupReport) -> None:
    for key, text_en, text_bn in br_profile.terms():
        term = TerminologyOverride.objects.for_org(organization).filter(key=key).first()
        if term is None:
            term = TerminologyOverride.objects.create(
                organization=organization, key=key, text_en=text_en, text_bn=text_bn
            )
            audit.record(
                None, "settings.terminology.created", term, audit.diff({}, audit.snapshot(term, TERM_FIELDS)),
                organization=organization,
            )  # fmt: skip
            report.add("terminology", key, CREATED)
        elif not term.is_active:
            report.add("terminology", key, CONFLICT, "removed by an admin")
        elif (term.text_en, term.text_bn) == (text_en, text_bn):
            report.add("terminology", key, UNCHANGED)
        else:
            report.add("terminology", key, CONFLICT, f"changed by an admin to {term.text_en!r} / {term.text_bn!r}")


def _modules(organization: Organization, report: SetupReport) -> None:
    for key in br_profile.MODULES_OFF:
        row = FeatureFlag.objects.filter(key=key, organization=organization).first()
        if row is None:
            row = FeatureFlag.objects.create(key=key, organization=organization, enabled=False)
            audit.record(
                None, "settings.module.changed", row, {"key": key, "before": None, "after": False},
                organization=organization,
            )  # fmt: skip
            report.add("module", key, CREATED, "off")
        elif row.enabled is False:
            report.add("module", key, UNCHANGED, "off")
        else:
            report.add("module", key, CONFLICT, "turned on by an admin")


def _theme(organization: Organization, report: SetupReport) -> None:
    key, wanted = br_profile.THEME_KEY, br_profile.THEME_VALUE
    row = SettingValue.objects.filter(key=key, level=Level.ORGANIZATION.value, organization=organization).first()
    if row is None:
        settings_services.set_value(None, key, wanted, organization=organization)
        report.add("setting", key, CREATED, wanted)
    elif row.value == wanted:
        report.add("setting", key, UNCHANGED, wanted)
    else:
        report.add("setting", key, CONFLICT, f"set by an admin to {row.value!r}")


def _permissions(report: SetupReport) -> None:
    created, updated, deactivated = rbac_services.sync_permissions()
    for label, count in (("created", created), ("updated", updated), ("deactivated", deactivated)):
        if count:
            report.add("permissions", label, CREATED, f"{count} {label}")
    if not (created or updated or deactivated):
        report.add("permissions", "registry", UNCHANGED)


@transaction.atomic
def apply_br_defaults() -> SetupReport:
    """Apply BR's defaults on top of Smart Inventory. Idempotent: a second run changes nothing. A value an admin
    changed is never overwritten; it is reported as a conflict. Raises when a key listed in the module docs is not
    registered (a programming error)."""
    problems = registry_problems()
    if problems:
        raise ImproperlyConfigured("BR registry is incomplete: " + "; ".join(problems))
    report = SetupReport()
    _permissions(report)
    organization = _organization(report)
    _terminology(organization, report)
    _modules(organization, report)
    _theme(organization, report)
    return report


def describe(report: SetupReport) -> list[str]:
    """Report lines for the command: every change and conflict, then a summary."""
    lines: list[Any] = [
        f"{i.status.upper():9} {i.area}: {i.name}" + (f" ({i.detail})" if i.detail else "")
        for i in report.items
        if i.status != UNCHANGED
    ]
    lines.append(f"{report.changes} changes, {report.unchanged} unchanged, {len(report.conflicts)} conflicts")
    return lines


# ---------------------------------------------------------------- offices (1.1, D-BR-003, D-BR-004)
OFFICE_FIELDS = ("key", "display_code", "level", "parent", "name_bn", "name_en", "status", "station_code", "lat", "lon")
CODE_RE = re.compile(r"^[A-Z0-9]{1,12}$")

# office level -> core org unit type. A level the admin adds later maps to a plain OFFICE.
UNIT_TYPES = {
    "HQ": OrgUnitType.HQ,
    "ZONE": OrgUnitType.ZONE,
    "DIV": OrgUnitType.DIVISION,
    "SUBDIV": OrgUnitType.OFFICE,
    "SSAEWAY": OrgUnitType.DEPOT,
}


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


SYSTEM_SUB = "br-system"


def system_actor() -> User:
    """The internal user BR posts core steps as, after BR's own checks (D-BR-037). It cannot sign in (no Keycloak
    account, no password); BR's own audit records the real person."""
    user, _ = User.objects.get_or_create(
        keycloak_sub=SYSTEM_SUB,
        defaults={"username": SYSTEM_SUB, "display_name": "BR system", "is_super_admin": True, "is_active": True},
    )
    return user


def br_organization() -> Organization:
    """The Bangladesh Railway organization that `br_setup` creates."""
    organization = Organization.objects.filter(code=br_profile.ORG_CODE).first()
    if organization is None:
        raise ImproperlyConfigured("The BR organization is missing: run `python manage.py br_setup` first.")
    return organization


def make_key(level: OfficeLevel, display_code: str, den_number: int | None = None) -> str:
    """The unique system key (D-BR-004): `HQ`, `CE-E`, `DEN1-DA` (`DEN-LMH` when it has no number), `SUBDIV-DA`,
    `SSAE/WAY-CML`. Codes repeat across levels (`DA` is a store, a sub-division and three divisions), so the key adds
    the level."""
    code = level.code
    if code == "HQ":
        return "HQ"
    if code == "ZONE":
        return f"CE-{display_code}"
    if code == "DIV":
        if den_number is None:  # the only DEN of a division is written without a number (`DEN-LMH`)
            return f"DEN-{display_code}"
        if den_number < 1:
            raise _invalid("den_number", "The DEN number is 1 or more.", "ডিইএন নম্বর ১ বা তার বেশি।", "invalid")
        return f"DEN{den_number}-{display_code}"
    if code == "SUBDIV":
        return f"SUBDIV-{display_code}"
    if code == "SSAEWAY":
        return f"SSAE/WAY-{display_code}"
    return f"{code}-{display_code}"  # a level added by the admin


def unit_code(key: str) -> str:
    """The core org unit and warehouse code of an office. Warehouse codes cannot hold `/`."""
    return key.replace("/", "")


def _check_names(name_bn: str, name_en: str) -> None:
    if not name_en.strip():
        raise _invalid("name_en", "Enter the English name.", "ইংরেজি নামটি দিন।", "required")
    if not name_bn.strip():
        raise _invalid("name_bn", "Enter the Bangla name.", "বাংলা নামটি দিন।", "required")


def _check_status(status: str) -> str:
    if status not in OfficeStatus.values or status == OfficeStatus.INACTIVE:
        raise _invalid(
            "status",
            "Choose Existing, Proposed or Piloted. Use deactivate to make an office inactive.",
            "বিদ্যমান, প্রস্তাবিত বা পাইলট বেছে নিন। নিষ্ক্রিয় করতে নিষ্ক্রিয় করুন বাটন ব্যবহার করুন।",
        )
    return status


def _check_geo(lat: Decimal | float | None, lon: Decimal | float | None) -> None:
    if lat is not None and not -90 <= float(lat) <= 90:
        raise _invalid("lat", "Latitude is between -90 and 90.", "অক্ষাংশ -৯০ থেকে ৯০ এর মধ্যে হবে।")
    if lon is not None and not -180 <= float(lon) <= 180:
        raise _invalid("lon", "Longitude is between -180 and 180.", "দ্রাঘিমাংশ -১৮০ থেকে ১৮০ এর মধ্যে হবে।")


def _level_above(level: OfficeLevel) -> OfficeLevel | None:
    return OfficeLevel.objects.filter(rank__lt=level.rank).order_by("-rank").first()


def _check_parent(level: OfficeLevel, parent: Office | None) -> None:
    """The top level has no parent; every other level sits directly under the level above it."""
    above = _level_above(level)
    if parent is None:
        if above is not None:
            raise _invalid("parent", "Choose the parent office.", "মূল অফিস বেছে নিন।", "required")
        return
    if above is None or parent.level_id != above.pk:
        raise _invalid(
            "parent",
            "The parent office must be on the level directly above.",
            "মূল অফিস অবশ্যই ঠিক উপরের স্তরের হতে হবে।",
            "wrong_level",
        )
    if parent.status == OfficeStatus.INACTIVE:
        raise _invalid("parent", "The parent office is inactive.", "মূল অফিসটি নিষ্ক্রিয়।", "inactive")


def _office_snapshot(office: Office) -> dict[str, object]:
    return audit.snapshot(office, OFFICE_FIELDS)


@transaction.atomic
def create_office(
    *,
    level: OfficeLevel,
    parent: Office | None,
    display_code: str,
    name_bn: str,
    name_en: str,
    status: str = OfficeStatus.ACTIVE,
    station_code: str | None = None,
    lat: Decimal | float | None = None,
    lon: Decimal | float | None = None,
    den_number: int | None = None,
    address: str = "",
    phone: str = "",
    email: str = "",
    sort: int = 0,
    actor: User | None = None,
    refresh_scopes: bool = True,
) -> Office:
    """Create the office, its core org unit under the parent's org unit and, for a store level, a core warehouse.
    Everything goes through core services (D-BR-003); nothing here writes those tables directly.
    `refresh_scopes=False`: the caller adds many offices and calls `on_office_tree_changed` once, after the last."""
    organization = br_organization()
    display_code = display_code.strip().upper()
    if not CODE_RE.match(display_code):
        raise _invalid(
            "display_code",
            "The code uses capital letters and digits (up to 12).",
            "কোডে বড় হাতের অক্ষর ও সংখ্যা থাকবে (সর্বোচ্চ ১২)।",
        )
    _check_names(name_bn, name_en)
    status = _check_status(status)
    _check_geo(lat, lon)
    _check_parent(level, parent)
    key = make_key(level, display_code, den_number)
    if Office.objects.for_org(organization).filter(key=key).exists():
        raise _invalid(
            "display_code",
            f"The key {key} is already used. Choose another code.",
            f"{key} কীটি ইতিমধ্যে ব্যবহৃত। অন্য কোড বেছে নিন।",
            "duplicate",
        )
    unit = org_services.create_org_unit(
        None,  # system: br.org.manage (checked by the caller) authorizes the core rows (D-BR-017)
        organization,
        {
            "code": unit_code(key),
            "name_en": name_en.strip(),
            "name_bn": name_bn.strip(),
            "type": UNIT_TYPES.get(level.code, OrgUnitType.OFFICE),
            "parent": parent.org_unit_id if parent else None,
        },
    )
    warehouse = None
    if level.is_store:
        warehouse = warehouse_services.create_warehouse(
            None,
            organization,
            {
                "code": unit_code(key),
                "name_en": name_en.strip(),
                "name_bn": name_bn.strip(),
                "warehouse_type": WarehouseType.DEPOT,
                "org_unit": unit.pk,
                "address": address,
                "latitude": lat,
                "longitude": lon,
            },
        )
    office = Office.objects.create(
        organization=organization, key=key, display_code=display_code, level=level, parent=parent,
        name_bn=name_bn.strip(), name_en=name_en.strip(), status=status, org_unit=unit, warehouse=warehouse,
        station_code=station_code, lat=lat, lon=lon, address=address, phone=phone, email=email, sort=sort,
        created_by=actor, updated_by=actor,
    )  # fmt: skip
    audit.record(
        actor, "br_org.office.created", office, audit.diff({}, _office_snapshot(office)),
        organization=organization, org_unit_id=unit.pk,
    )  # fmt: skip
    create_office_roles(office)  # from the level's templates; system work, allowed by br.org.manage
    if refresh_scopes:
        on_office_tree_changed(organization)
    return office


def announce_office_created(office: Office, actor: User) -> None:
    """Tell the people the matrix names that a person added one office (not called by imports and seeds)."""
    from apps.br_comms.notify import services as notify  # a late import: br_comms reads br_org

    notify.emit("br.office.created", office=office, actor=actor, ref=("office", str(office.pk)))


UPDATABLE = ("name_bn", "name_en", "address", "phone", "email", "station_code", "lat", "lon", "sort", "status")


@transaction.atomic
def update_office(office: Office, *, actor: User | None = None, **changes: object) -> Office:
    """Names, contact details, position, order and status (Existing / Proposed / Piloted). The key, code, level and
    parent never change here (`move_office` re-parents); names and position are mirrored to the org unit and the
    warehouse."""
    unknown = set(changes) - set(UPDATABLE)
    if unknown:
        raise _invalid(
            "fields", f"These fields cannot be changed here: {', '.join(sorted(unknown))}.",
            "এই ঘরগুলো এখানে পরিবর্তন করা যায় না।", "read_only",
        )  # fmt: skip
    if office.status == OfficeStatus.INACTIVE:
        raise ConflictError(
            "The office is inactive. Reactivate it first.", message_bn="অফিসটি নিষ্ক্রিয়। আগে সক্রিয় করুন।"
        )
    before = _office_snapshot(office)
    name_bn = str(changes.get("name_bn", office.name_bn))
    name_en = str(changes.get("name_en", office.name_en))
    _check_names(name_bn, name_en)
    if "status" in changes:
        changes["status"] = _check_status(str(changes["status"]))
    _check_geo(changes.get("lat", office.lat), changes.get("lon", office.lon))  # type: ignore[arg-type]
    for name, value in changes.items():
        setattr(office, name, value)
    office.name_bn, office.name_en = name_bn.strip(), name_en.strip()
    office.updated_by = actor
    office.save()
    if {"name_bn", "name_en"} & changes.keys():
        org_services.update_org_unit(None, office.org_unit, {"name_en": office.name_en, "name_bn": office.name_bn})  # type: ignore[arg-type]
    if office.warehouse is not None and {"name_bn", "name_en", "address", "lat", "lon"} & changes.keys():
        warehouse_services.update_warehouse(
            None, office.warehouse,
            {"name_en": office.name_en, "name_bn": office.name_bn, "address": office.address,
             "latitude": office.lat, "longitude": office.lon},
        )  # fmt: skip
    audit.record(
        actor, "br_org.office.updated", office, audit.diff(before, _office_snapshot(office)),
        organization=office.organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
    return office


@transaction.atomic
def move_office(office: Office, new_parent: Office, *, actor: User | None = None) -> Office:
    """Re-parent an office and its core org unit together. A cycle is refused. Scope is recomputed from 1.3."""
    if new_parent.pk == office.pk or selectors.is_descendant(new_parent, office):
        raise _invalid(
            "parent", "An office cannot be moved under itself or one of its own sub-offices.",
            "অফিসকে নিজের বা নিজের অধীন অফিসের নিচে সরানো যাবে না।", "cycle",
        )  # fmt: skip
    if new_parent.organization_id != office.organization_id:
        raise _invalid("parent", "Parent office not found.", "মূল অফিস পাওয়া যায়নি।", "not_found")
    _check_parent(office.level, new_parent)
    before = _office_snapshot(office)
    org_services.move_org_unit(None, office.org_unit, new_parent.org_unit_id)  # type: ignore[arg-type]
    office.parent = new_parent
    office.updated_by = actor
    office.save()
    audit.record(
        actor, "br_org.office.moved", office, audit.diff(before, _office_snapshot(office)),
        organization=office.organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
    on_office_tree_changed(office.organization)  # the scope of every role above or below changes with the tree
    return office


@transaction.atomic
def deactivate_office(office: Office, *, actor: User | None = None) -> Office:
    """Make an office inactive. Refused while it has active sub-offices, while its store holds stock (core refuses
    that) or while it has open documents or transfers."""
    if office.status == OfficeStatus.INACTIVE:
        return office
    if office.children.exclude(status=OfficeStatus.INACTIVE).exists():
        raise ConflictError(
            "Deactivate or move the sub-offices first.", message_bn="আগে অধীন অফিসগুলো নিষ্ক্রিয় বা সরিয়ে নিন।",
            code="has_children",
        )  # fmt: skip
    if office.warehouse_id is not None and selectors.has_open_documents(office):
        raise ConflictError(
            "The store has open documents or transfers. Finish or cancel them first.",
            message_bn="স্টোরে খোলা ডকুমেন্ট বা স্থানান্তর আছে। আগে সেগুলো শেষ বা বাতিল করুন।",
            code="has_open_documents",
        )  # fmt: skip
    before = _office_snapshot(office)
    if office.warehouse is not None:  # core refuses (409 has_stock) when any balance is not zero
        warehouse_services.set_warehouse_status(None, office.warehouse, OperationalStatus.INACTIVE)
    org_services.set_org_unit_active(None, office.org_unit, False)  # type: ignore[arg-type]
    office.status = OfficeStatus.INACTIVE
    office.updated_by = actor
    office.save()
    audit.record(
        actor, "br_org.office.deactivated", office, audit.diff(before, _office_snapshot(office)),
        organization=office.organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
    for profile in office.role_profiles.select_related("role"):  # nobody holds a role of a closed office
        rbac_services.set_role_active(None, profile.role, False)  # type: ignore[arg-type]
    on_office_tree_changed(office.organization)
    return office


@transaction.atomic
def reactivate_office(office: Office, *, actor: User | None = None) -> Office:
    """Bring an inactive office back as Existing. Its parent has to be active."""
    if office.status != OfficeStatus.INACTIVE:
        return office
    if office.parent_id is not None and office.parent.status == OfficeStatus.INACTIVE:  # type: ignore[union-attr]
        raise ConflictError(
            "Reactivate the parent office first.", message_bn="আগে মূল অফিস সক্রিয় করুন।", code="parent_inactive"
        )
    before = _office_snapshot(office)
    org_services.set_org_unit_active(None, office.org_unit, True)  # type: ignore[arg-type]
    if office.warehouse is not None:
        warehouse_services.set_warehouse_status(None, office.warehouse, OperationalStatus.ACTIVE)
    office.status = OfficeStatus.ACTIVE
    office.updated_by = actor
    office.save()
    audit.record(
        actor, "br_org.office.reactivated", office, audit.diff(before, _office_snapshot(office)),
        organization=office.organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
    for profile in office.role_profiles.select_related("role"):
        rbac_services.set_role_active(None, profile.role, True)  # type: ignore[arg-type]
    on_office_tree_changed(office.organization)
    return office


# ---------------------------------------------------------------- loading an organogram file (1.2)
class OrganogramError(ValueError):
    """The file cannot be loaded. Raised before anything is written."""


STATUS_FROM_FILE = {"E": OfficeStatus.ACTIVE, "P": OfficeStatus.PROPOSED, "L": OfficeStatus.PILOTED}
DEN_CODE_RE = re.compile(r"^DEN(\d*)-([A-Z0-9]+)$")


@dataclass(frozen=True)
class OfficeSpec:
    level: str
    key: str
    parent_key: str | None
    display_code: str
    name_bn: str
    name_en: str
    status: str
    station_code: str | None = None
    den_number: int | None = None
    lat: float | None = None
    lon: float | None = None
    note: str = ""
    sort: int = 0


def _status(node: dict[str, Any]) -> str:
    if node.get("status") in STATUS_FROM_FILE:
        return STATUS_FROM_FILE[node["status"]]
    return OfficeStatus.PROPOSED if node.get("proposed") else OfficeStatus.ACTIVE


def parse_organogram(data: dict[str, Any], levels: dict[str, OfficeLevel]) -> list[OfficeSpec]:
    """The offices of `docs/data/organogram-v7.json` (hq, zones, dens, subs, ssae), parents before children. The whole
    file is checked first: a key that appears twice stops the load before anything is written."""
    specs: list[OfficeSpec] = []

    def add(level: str, parent: str | None, node: dict[str, Any], display: str, den: int | None = None) -> str:
        key = make_key(levels[level], display, den)
        note = f"AEN code {node['aen_code_override']}" if node.get("aen_code_override") else ""
        specs.append(
            OfficeSpec(
                level, key, parent, display, node["bn"], node["en"], _status(node), node.get("station"), den,
                node.get("lat"), node.get("lon"), note, len(specs),
            )
        )  # fmt: skip
        return key

    hq = data["hq"]
    hq_key = add("HQ", None, hq, hq["code"])
    for zone in data["zones"]:
        zone_key = add("ZONE", hq_key, zone, zone["code"].removeprefix("CE-"))
        for den in zone["dens"]:
            match = DEN_CODE_RE.match(den["code"])
            if match is None:
                raise OrganogramError(f"DEN code {den['code']!r} must look like DEN1-DA or DEN-LMH")
            number = int(match.group(1)) if match.group(1) else None
            den_key = add("DIV", zone_key, den, match.group(2), number)
            for sub in den["subs"]:
                sub_key = add("SUBDIV", den_key, sub, sub["code"])
                for store in sub["ssae"]:
                    add("SSAEWAY", sub_key, store, store["code"])
    seen: dict[str, int] = {}
    for spec in specs:
        seen[spec.key] = seen.get(spec.key, 0) + 1
    clashes = sorted(k for k, n in seen.items() if n > 1)
    if clashes:
        raise OrganogramError(
            "These office keys appear more than once (give one of them another display code): " + ", ".join(clashes)
        )
    return specs


@dataclass
class ImportReport:
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    by_level: dict[str, int] = field(default_factory=dict)


@transaction.atomic
def import_organogram(
    data: dict[str, Any], *, actor: User | None = None, on_created: Callable[[Office], None] | None = None
) -> ImportReport:
    """Load an organogram file. Idempotent: an office that exists (by key) is left alone, updated when its names,
    status or station differ, or moved when its parent differs; a missing one is created with `create_office`, so
    every store gets its warehouse. `on_created(office)` lets the seed record what it made."""
    organization = br_organization()
    levels = {level.code: level for level in OfficeLevel.objects.all()}
    missing = {"HQ", "ZONE", "DIV", "SUBDIV", "SSAEWAY"} - set(levels)
    if missing:
        raise OrganogramError(
            f"Office levels are missing ({', '.join(sorted(missing))}): run seed_br_demo --only levels"
        )
    specs = parse_organogram(data, levels)
    report = ImportReport()
    offices: dict[str, Office] = {}
    for spec in specs:
        existing = Office.objects.for_org(organization).filter(key=spec.key).first()
        parent = offices[spec.parent_key] if spec.parent_key else None
        if existing is None:
            office = create_office(
                level=levels[spec.level], parent=parent, display_code=spec.display_code, name_bn=spec.name_bn,
                name_en=spec.name_en, status=spec.status, station_code=spec.station_code, lat=spec.lat,
                lon=spec.lon, den_number=spec.den_number, sort=spec.sort, actor=actor, refresh_scopes=False,
            )  # fmt: skip
            report.created += 1
            if on_created is not None:
                on_created(office)
        else:
            office = existing
            changes: dict[str, object] = {
                name: getattr(spec, name)
                for name in ("name_bn", "name_en", "station_code", "sort")
                if getattr(existing, name) != getattr(spec, name)
            }
            active = existing.status != OfficeStatus.INACTIVE
            if active and existing.status != spec.status:
                changes["status"] = spec.status
            moved = active and parent is not None and existing.parent_id != parent.pk
            if changes and active:
                office = update_office(existing, actor=actor, **changes)
            if moved and parent is not None:
                office = move_office(office, parent, actor=actor)
            if (changes and active) or moved:
                report.updated += 1
            else:
                report.unchanged += 1
        offices[spec.key] = office
        report.by_level[spec.level] = report.by_level.get(spec.level, 0) + 1
    if report.created:
        on_office_tree_changed(organization)
    return report


# ---------------------------------------------------------------- office roles and scope (1.3, D-BR-017)
POST_RE = re.compile(r"^[A-Z][A-Z0-9-]{0,19}$")
MAP_VIEW, MAP_EDIT = "br.map.view", "br.map.edit"
PROFILE_FIELDS = (
    "post",
    "role_type",
    "dashboard_type",
    "scope_mode",
    "auto_include",
    "own_records_only",
    "map_view",
    "map_edit",
)


def role_code_for(office: Office, post: str) -> str:
    """`SSAE-CML`, `AEN-CML`, `CE-E`, `DG-HQ`; a DEN takes its office key (`DEN1-CTG`, `DEN-LMH`) (D-BR-004)."""
    if office.level.code == "DIV" and post == "DEN":
        return office.key
    return f"{post}-{office.display_code}"


def _permission_codes(base: list[str], map_view: bool, map_edit: bool) -> list[str]:
    """A role's codes: its own plus the two map codes its flags switch on."""
    codes = [c for c in base if c not in (MAP_VIEW, MAP_EDIT)]
    if map_view:
        codes.append(MAP_VIEW)
    if map_edit:
        codes.append(MAP_EDIT)
    return list(dict.fromkeys(codes))


def _check_choice(field: str, value: str, choices: type[Any]) -> str:
    if value not in choices.values:
        raise _invalid(field, f"Unknown {field.replace('_', ' ')}.", "অজানা মান।")
    return value


def _profile_snapshot(profile: BrRoleProfile) -> dict[str, object]:
    return audit.snapshot(profile, PROFILE_FIELDS)


def _build_profile(
    office: Office,
    *,
    post: str,
    name_en: str,
    name_bn: str,
    role_type: str,
    dashboard_type: str,
    permissions: list[str],
    scope_mode: str,
    auto_include: bool,
    own_records_only: bool,
    map_view: bool,
    map_edit: bool,
    template: OfficeRoleTemplate | None,
    actor: User | None,
) -> BrRoleProfile:
    post = post.strip().upper()
    if not POST_RE.match(post):
        raise _invalid("post", "The post uses capital letters, digits and `-` (up to 20).", "পদের কোড ভুল।")
    _check_choice("role_type", role_type, RoleType)
    _check_choice("dashboard_type", dashboard_type, DashboardType)
    _check_choice("scope_mode", scope_mode, ScopeMode)
    if BrRoleProfile.objects.filter(office=office, post=post).exists():
        raise _invalid("post", f"{post} already exists in this office.", f"{post} এই অফিসে ইতিমধ্যে আছে।", "duplicate")
    # The system itself (seed, import) writes the usual scope at once; `refresh_role_scope` then finds nothing to do.
    # For a person the role starts with no reach, and the rule below gives it, as before.
    own_unit = actor is None and auto_include and (scope_mode == ScopeMode.SUBTREE or office.warehouse_id is not None)
    role = rbac_services.create_role(
        actor,
        office.organization,
        {
            "code": role_code_for(office, post),
            "name_en": f"{name_en} {office.name_en}".strip(),
            "name_bn": f"{name_bn} {office.name_bn}".strip(),
            "permissions": _permission_codes(permissions, map_view, map_edit),
            "default_scope_type": ScopeType.ORG_UNIT if own_unit else ScopeType.NONE,
            "default_org_unit": office.org_unit_id if own_unit else None,
        },
    )
    profile = BrRoleProfile.objects.create(
        role=role, office=office, template=template, post=post, role_type=role_type, dashboard_type=dashboard_type,
        scope_mode=scope_mode, auto_include=auto_include, own_records_only=own_records_only,
        map_view=map_view, map_edit=map_edit, created_by=actor, updated_by=actor,
    )  # fmt: skip
    refresh_role_scope(profile)
    audit.record(
        actor, "br_org.role.created", profile, audit.diff({}, _profile_snapshot(profile)),
        organization=office.organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
    return profile


@transaction.atomic
def create_office_roles(office: Office, *, actor: User | None = None) -> list[BrRoleProfile]:
    """Create the roles of the office's level from the role templates (`SSAE-CML`, `SK-CML`, ...). Idempotent: a post
    the office already has is left alone. Returns the new profiles."""
    created: list[BrRoleProfile] = []
    have = set(office.role_profiles.values_list("post", flat=True))
    for template in OfficeRoleTemplate.objects.filter(level=office.level, is_active=True):
        if template.post in have:
            continue
        created.append(
            _build_profile(
                office, post=template.post, name_en=template.name_en, name_bn=template.name_bn,
                role_type=template.role_type, dashboard_type=template.dashboard_type,
                permissions=list(template.permissions), scope_mode=template.scope_mode,
                auto_include=template.auto_include, own_records_only=template.own_records_only,
                map_view=template.map_view, map_edit=template.map_edit, template=template, actor=actor,
            )
        )  # fmt: skip
    return created


@transaction.atomic
def create_missing_office_roles(organization: Organization, *, actor: User | None = None) -> list[BrRoleProfile]:
    """Give every office the roles its level's templates define and it does not have yet (the retro-fit for offices
    made before the templates existed, and for templates an admin adds later)."""
    created: list[BrRoleProfile] = []
    for office in Office.objects.for_org(organization).exclude(status=OfficeStatus.INACTIVE).select_related("level"):
        created += create_office_roles(office, actor=actor)
    return created


@transaction.atomic
def create_role_for_office(
    office: Office,
    *,
    post: str,
    template: OfficeRoleTemplate | None = None,
    name_en: str = "",
    name_bn: str = "",
    role_type: str = RoleType.MONITORING,
    dashboard_type: str = DashboardType.SUBDIV,
    permissions: list[str] | None = None,
    scope_mode: str = ScopeMode.SUBTREE,
    auto_include: bool = True,
    own_records_only: bool = False,
    map_view: bool = True,
    map_edit: bool = False,
    actor: User | None = None,
) -> BrRoleProfile:
    """One more role for an office: from a template of its level (`template`), or a custom one. The core guards apply to
    `actor`: they cannot give a role permissions they do not hold themselves."""
    if office.status == OfficeStatus.INACTIVE:
        raise ConflictError("The office is inactive.", message_bn="অফিসটি নিষ্ক্রিয়।", code="inactive")
    if template is not None:
        if template.level_id != office.level_id:
            raise _invalid("template", "That template is for another level.", "টেমপ্লেটটি অন্য স্তরের।", "wrong_level")
        return _build_profile(
            office, post=template.post, name_en=name_en or template.name_en, name_bn=name_bn or template.name_bn,
            role_type=template.role_type, dashboard_type=template.dashboard_type,
            permissions=list(template.permissions) if permissions is None else permissions,
            scope_mode=template.scope_mode, auto_include=template.auto_include,
            own_records_only=template.own_records_only, map_view=template.map_view, map_edit=template.map_edit,
            template=template, actor=actor,
        )  # fmt: skip
    _check_names(name_bn, name_en)
    return _build_profile(
        office, post=post, name_en=name_en, name_bn=name_bn, role_type=role_type, dashboard_type=dashboard_type,
        permissions=permissions or [], scope_mode=scope_mode, auto_include=auto_include,
        own_records_only=own_records_only, map_view=map_view, map_edit=map_edit, template=None, actor=actor,
    )  # fmt: skip


PROFILE_EDITABLE = {
    "name_en", "name_bn", "dashboard_type", "role_type", "permissions", "scope_mode", "auto_include",
    "own_records_only", "map_view", "map_edit", "extra_offices", "excluded_offices",
}  # fmt: skip


@transaction.atomic
def update_role_profile(profile: BrRoleProfile, *, actor: User | None = None, **changes: Any) -> BrRoleProfile:
    """Change a role's names, permissions, dashboard, map flags or scope rule (mode, auto-include, extra and excluded
    offices). The post and the office never change. Permission and name edits go through core's `update_role`, so the
    core guards (can't grant what you don't hold, can't edit your own role) apply to `actor`."""
    unknown = set(changes) - PROFILE_EDITABLE
    if unknown:
        raise _invalid(
            "fields",
            f"These fields cannot be changed: {', '.join(sorted(unknown))}.",
            "পরিবর্তনযোগ্য নয়।",
            "read_only",
        )
    before = _profile_snapshot(profile)
    if "dashboard_type" in changes:
        _check_choice("dashboard_type", changes["dashboard_type"], DashboardType)
    if "role_type" in changes:
        _check_choice("role_type", changes["role_type"], RoleType)
    if "scope_mode" in changes:
        _check_choice("scope_mode", changes["scope_mode"], ScopeMode)
    for name in (
        "dashboard_type",
        "role_type",
        "scope_mode",
        "auto_include",
        "own_records_only",
        "map_view",
        "map_edit",
    ):
        if name in changes:
            setattr(profile, name, changes[name])
    extras = list(changes["extra_offices"]) if "extra_offices" in changes else list(profile.extra_offices.all())
    excluded = (
        list(changes["excluded_offices"]) if "excluded_offices" in changes else list(profile.excluded_offices.all())
    )
    for office in extras + excluded:
        if office.organization_id != profile.office.organization_id:
            raise _invalid("offices", "Office not found.", "অফিস পাওয়া যায়নি।", "not_found")
    if {o.pk for o in extras} & {o.pk for o in excluded}:
        raise _invalid(
            "excluded_offices", "An office cannot be both added and excluded.",
            "একই অফিস যোগ ও বাদ দুটোতে থাকতে পারে না।", "conflict",
        )  # fmt: skip
    profile.updated_by = actor
    profile.save()
    if "extra_offices" in changes:
        profile.extra_offices.set(extras)
    if "excluded_offices" in changes:
        profile.excluded_offices.set(excluded)
    role_data: dict[str, Any] = {k: changes[k] for k in ("name_en", "name_bn") if k in changes}
    if {"permissions", "map_view", "map_edit"} & changes.keys():
        base = (
            list(changes["permissions"])
            if "permissions" in changes
            else rbac_selectors.role_permission_codes(profile.role)
        )
        role_data["permissions"] = _permission_codes(base, profile.map_view, profile.map_edit)
    if role_data:
        rbac_services.update_role(actor, profile.role, role_data)  # type: ignore[arg-type]
    refresh_role_scope(profile)
    audit.record(
        actor, "br_org.role.updated", profile, audit.diff(before, _profile_snapshot(profile)),
        organization=profile.office.organization, org_unit_id=profile.office.org_unit_id,
    )  # fmt: skip
    return profile


def scope_spec(profile: BrRoleProfile, children: dict[Any, list[Office]] | None = None) -> tuple[str, Any, list[Any]]:
    """The core default scope a profile's rule gives right now: (scope type, org unit id, warehouse ids).

    - A subtree that follows the tree (auto-include, no extra or excluded offices) is the core ORG_UNIT scope of the
      office's unit: core looks the stores up live, so a new office under it is in reach at once.
    - A store's own role (`SELF`) is its own unit (a store has nothing under it).
    - Anything else (extra or excluded offices, auto-include off, `SELF` on an office that holds no stock) is an
      explicit list of store warehouses, worked out here and re-worked by `on_office_tree_changed`."""
    office = profile.office
    extras = list(profile.extra_offices.all())
    excluded = list(profile.excluded_offices.all())
    simple = not extras and not excluded
    if simple and profile.auto_include and (profile.scope_mode == ScopeMode.SUBTREE or office.warehouse_id):
        return ScopeType.ORG_UNIT, office.org_unit_id, []
    if children is None:
        children = selectors.children_map(office.organization_id)
    reach: list[Office] = [] if profile.scope_mode == ScopeMode.SELF else selectors.subtree(office, children)
    if profile.scope_mode == ScopeMode.SELF and office.status != OfficeStatus.INACTIVE:
        reach = [office]
    for extra in extras:
        reach += selectors.subtree(extra, children)
    dropped = {o.pk for ex in excluded for o in selectors.subtree(ex, children)}
    ids = sorted(
        {o.warehouse_id for o in reach if o.warehouse_id and o.pk not in dropped and o.status != OfficeStatus.INACTIVE},
        key=str,
    )
    return ScopeType.WAREHOUSES, None, ids


def refresh_role_scope(profile: BrRoleProfile, *, children: dict[Any, list[Office]] | None = None) -> bool:
    """Write the scope the profile's rule gives into the core role (its default scope). Returns True when it changed.
    Core then computes what every holder of the role reaches (`effective_scope`); nothing else holds scope."""
    scope_type, unit_id, warehouse_ids = scope_spec(profile, children)
    role = profile.role
    same = (
        role.default_scope_type == scope_type
        and role.default_org_unit_id == unit_id
        and set(rbac_selectors.role_warehouse_ids(role)) == set(warehouse_ids)
    )
    if same:
        return False
    rbac_services.update_role(
        None,  # type: ignore[arg-type]  # the system does it, not a person
        role,
        {"default_scope_type": scope_type, "default_org_unit": unit_id, "default_warehouses": warehouse_ids},
    )
    return True


@transaction.atomic
def on_office_tree_changed(organization: Organization) -> int:
    """The office tree changed (an office was added, moved, closed or reopened): re-work every explicit role scope that
    follows the tree, in one transaction, and expire core's cached permissions. Returns how many roles changed."""
    profiles = list(
        BrRoleProfile.objects.filter(
            office__organization=organization, auto_include=True, role__default_scope_type=ScopeType.WAREHOUSES
        ).select_related("office", "role")
    )
    changed = 0
    if profiles:
        children = selectors.children_map(organization.pk)
        changed = sum(refresh_role_scope(profile, children=children) for profile in profiles)
    rbac_selectors.bump_rbac_version(organization)
    return changed


@transaction.atomic
def change_office(
    office: Office,
    *,
    parent: Office | None = None,
    status: str | None = None,
    actor: User | None = None,
    **fields: object,
) -> Office:
    """One edit of an office, as the screen sends it: details (`update_office`), a new parent (`move_office`) and a
    status change (INACTIVE closes it, anything else on a closed office reopens it)."""
    if office.status == OfficeStatus.INACTIVE and status and status != OfficeStatus.INACTIVE:
        office = reactivate_office(office, actor=actor)
    if fields or (status and status not in (OfficeStatus.INACTIVE, office.status)):
        details = dict(fields)
        if status and status != OfficeStatus.INACTIVE:
            details["status"] = status
        if details:
            office = update_office(office, actor=actor, **details)
    if parent is not None and parent.pk != office.parent_id:
        office = move_office(office, parent, actor=actor)
    if status == OfficeStatus.INACTIVE:
        office = deactivate_office(office, actor=actor)
    return office
