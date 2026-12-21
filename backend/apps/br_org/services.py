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
from core.rbac import services as rbac_services
from core.settings_registry import registry as settings_registry
from core.settings_registry import services as settings_services
from core.settings_registry.models import FeatureFlag, SettingValue, TerminologyOverride
from core.settings_registry.registry import Level

from . import br_profile, selectors, settings_index
from .models import Office, OfficeLevel, OfficeStatus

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


def _check_parent(level: OfficeLevel, parent: Office | None) -> None:
    """The top level has no parent; every other level sits under a higher one (lower rank number)."""
    top = OfficeLevel.objects.order_by("rank").first()
    if parent is None:
        if top is None or level.rank != top.rank:
            raise _invalid("parent", "Choose the parent office.", "মূল অফিস বেছে নিন।", "required")
        return
    if parent.level.rank >= level.rank:
        raise _invalid(
            "parent",
            "The parent office must be on a higher level.",
            "মূল অফিস অবশ্যই উপরের স্তরের হতে হবে।",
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
) -> Office:
    """Create the office, its core org unit under the parent's org unit and, for a store level, a core warehouse.
    Everything goes through core services (D-BR-003); nothing here writes those tables directly."""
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
        actor,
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
            actor,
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
    return office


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
        org_services.update_org_unit(actor, office.org_unit, {"name_en": office.name_en, "name_bn": office.name_bn})  # type: ignore[arg-type]
    if office.warehouse_id is not None and {"name_bn", "name_en", "address", "lat", "lon"} & changes.keys():
        warehouse_services.update_warehouse(
            actor, office.warehouse,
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
    org_services.move_org_unit(actor, office.org_unit, new_parent.org_unit_id)  # type: ignore[arg-type]
    office.parent = new_parent
    office.updated_by = actor
    office.save()
    audit.record(
        actor, "br_org.office.moved", office, audit.diff(before, _office_snapshot(office)),
        organization=office.organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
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
    if office.warehouse_id is not None:  # core refuses (409 has_stock) when any balance is not zero
        warehouse_services.set_warehouse_status(actor, office.warehouse, OperationalStatus.INACTIVE)
    org_services.set_org_unit_active(actor, office.org_unit, False)  # type: ignore[arg-type]
    office.status = OfficeStatus.INACTIVE
    office.updated_by = actor
    office.save()
    audit.record(
        actor, "br_org.office.deactivated", office, audit.diff(before, _office_snapshot(office)),
        organization=office.organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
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
    org_services.set_org_unit_active(actor, office.org_unit, True)  # type: ignore[arg-type]
    if office.warehouse_id is not None:
        warehouse_services.set_warehouse_status(actor, office.warehouse, OperationalStatus.ACTIVE)
    office.status = OfficeStatus.ACTIVE
    office.updated_by = actor
    office.save()
    audit.record(
        actor, "br_org.office.reactivated", office, audit.diff(before, _office_snapshot(office)),
        organization=office.organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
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
                lon=spec.lon, den_number=spec.den_number, sort=spec.sort, actor=actor,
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
    return report
