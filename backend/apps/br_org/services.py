"""br_org: business logic (writes). Views and serializers stay thin."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from django.core.exceptions import ImproperlyConfigured
from django.db import transaction

from core.audit import services as audit
from core.organizations import services as org_services
from core.organizations.models import Organization
from core.rbac import registry as permission_registry
from core.rbac import services as rbac_services
from core.settings_registry import registry as settings_registry
from core.settings_registry import services as settings_services
from core.settings_registry.models import FeatureFlag, SettingValue, TerminologyOverride
from core.settings_registry.registry import Level

from . import br_profile, settings_index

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
