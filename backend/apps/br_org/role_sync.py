"""Bring existing roles up to date with the role templates in `seeds.ROLE_TEMPLATES` (`manage.py br_sync_roles`).

The seed only gives a role its permissions when the role is made, so later prompts that add a permission to a template
never reached the roles of an install that already existed. This adds what is missing (and with `prune` removes what a
template no longer gives) for every role made from a template that nobody customized, and gives the System Admin role
every permission there is. Customized roles are listed and left alone."""

from __future__ import annotations

from dataclasses import dataclass, field

from django.db import transaction

from core.organizations.models import Organization
from core.rbac import services as rbac_services
from core.rbac.models import Permission, Role, RolePermission

from . import services
from .models import BrRoleProfile, OfficeRoleTemplate
from .seeds import ROLE_TEMPLATES

ADMIN_ROLE = "BR-ADMIN"


@dataclass
class SyncReport:
    templates_changed: int = 0
    roles_changed: int = 0
    added: int = 0
    removed: int = 0
    customized: list[str] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)


@transaction.atomic
def sync_roles(*, prune: bool = False) -> SyncReport:
    organization = services.br_organization()
    rbac_services.sync_permissions()  # codes that came with the update
    report = SyncReport()
    wanted_by_post = {(t.level, t.post): list(t.codes) for t in ROLE_TEMPLATES}
    known = {p.code: p for p in Permission.objects.filter(is_active=True)}
    for template in OfficeRoleTemplate.objects.select_related("level"):
        codes = wanted_by_post.get((template.level.code, template.post))
        if codes is None:
            continue  # a template the admin made
        report.unknown += [c for c in codes if c not in known and c not in report.unknown]
        merged = list(dict.fromkeys([*codes] if prune else [*template.permissions, *codes]))
        if merged != list(template.permissions):
            template.permissions = merged
            template.save(update_fields=["permissions", "updated_at"])
            report.templates_changed += 1
    profiles = BrRoleProfile.objects.select_related("role", "template").filter(template__isnull=False)
    for profile in profiles.filter(role__organization=organization):
        role: Role = profile.role
        if role.is_customized:
            report.customized.append(role.code)
            continue
        # The map codes come from the role's own flags, not from the template's list, as when a role is made.
        codes = services._permission_codes(
            profile.template.permissions, profile.map_view, profile.map_edit  # type: ignore[union-attr]
        )
        wanted = {c for c in codes if c in known}
        have = {rp.permission.code: rp for rp in RolePermission.objects.filter(role=role).select_related("permission")}
        add = sorted(wanted - have.keys())
        drop = sorted(have.keys() - wanted) if prune else []
        if not add and not drop:
            continue
        RolePermission.objects.bulk_create([RolePermission(role=role, permission=known[c]) for c in add])
        RolePermission.objects.filter(role=role, permission__code__in=drop).delete()
        report.roles_changed += 1
        report.added += len(add)
        report.removed += len(drop)
    _complete_admin(organization, known, report)
    rbac_services._changed("rbac.role.synced", None, organization.pk)
    return report


def _complete_admin(organization: Organization, known: dict[str, Permission], report: SyncReport) -> None:
    """The System Admin role is made with every permission (`seeds`); it gets those that came later as well."""
    role = Role.objects.filter(organization=organization, code=ADMIN_ROLE).first()
    if role is None:
        return
    if role.is_customized:
        report.customized.append(role.code)
        return
    have = set(RolePermission.objects.filter(role=role).values_list("permission__code", flat=True))
    add = sorted(known.keys() - have)
    RolePermission.objects.bulk_create([RolePermission(role=role, permission=known[c]) for c in add])
    report.roles_changed += int(bool(add))
    report.added += len(add)
