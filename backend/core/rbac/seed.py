"""Demo roles and assignments (docs/REQUIREMENTS.md §4 and docs/MANUALS.md "Demo credentials").

Every organization gets its own copy of the standard roles. The demo users get their organization membership and their
role assignment. FUTURE(4.2): the warehouse lists of the WAREHOUSES assignments (WH-A, WH-B, WH-C) are seeded with the
warehouses; until then those assignments carry the permission with an empty warehouse list.
"""

from __future__ import annotations

from core.accounts.models import User
from core.common.seeding import SeedContext, SeedResult, seeder
from core.organizations import services as org_services
from core.organizations.models import Organization, OrganizationMembership, OrgUnit

from . import registry, selectors, services
from .default_roles import TEMPLATES
from .models import Permission, Role, RoleAssignment, RolePermission, ScopeMode

# username -> (organization code, role code, scope mode, org unit code)
DEMO_ASSIGNMENTS = {
    "orgadmin": ("SPECTRUM-DEMO", "ORG_ADMIN", ScopeMode.ORGANIZATION, None),
    "nazrul": ("SPECTRUM-DEMO", "STORE_INCHARGE", ScopeMode.ORG_UNIT, "HO"),  # + WH-A, WH-C (4.2)
    "abul": ("SPECTRUM-DEMO", "STORE_KEEPER", ScopeMode.WAREHOUSES, None),  # WH-A (4.2)
    "moinal": ("SPECTRUM-DEMO", "STORE_KEEPER", ScopeMode.WAREHOUSES, None),  # WH-A (4.2)
    "hossain": ("SPECTRUM-DEMO", "STORE_KEEPER", ScopeMode.WAREHOUSES, None),  # WH-B (4.2)
    "kamrul": ("SPECTRUM-DEMO", "STORE_KEEPER", ScopeMode.WAREHOUSES, None),  # WH-B (4.2)
    "sumi": ("SPECTRUM-DEMO", "SUPERVISOR", ScopeMode.WAREHOUSES, None),  # WH-A + WH-B (4.2)
    "rahima": ("SPECTRUM-DEMO", "REQUISITIONER", ScopeMode.ORG_UNIT, "ACC"),
    "mgmt": ("SPECTRUM-DEMO", "MANAGEMENT", ScopeMode.ORGANIZATION, None),
    "guard": ("SPECTRUM-DEMO", "GATE_GUARD", ScopeMode.WAREHOUSES, None),  # WH-A (4.2)
    "demo2admin": ("DEMO-2", "ORG_ADMIN", ScopeMode.ORGANIZATION, None),
}


# username -> an extra organization (membership only, no role there, never the default)
SHARED_MEMBERSHIPS = {"orgadmin": "DEMO-2"}


def _codes_for(template_codes: tuple[str, ...]) -> list[str]:
    registered = registry.codes()
    return sorted(registered if "*" in template_codes else registered & set(template_codes))


def ensure_default_roles(organization: Organization) -> tuple[int, int]:
    """Create the standard roles of the organization, or top up the permissions of the ones nobody has edited."""
    created = existing = 0
    for template in TEMPLATES:
        wanted = _codes_for(template.permissions)
        role = Role.objects.for_org(organization).filter(code=template.code).first()
        if role is None:
            services.create_role(
                None,
                organization,
                {
                    "code": template.code,
                    "name_en": template.name_en,
                    "name_bn": template.name_bn,
                    "default_scope_type": template.scope,
                    "permissions": wanted,
                },
                is_system=True,
            )
            created += 1
            continue
        existing += 1
        if not role.is_customized:  # permissions registered since the role was seeded
            have = set(selectors.role_permission_codes(role))
            missing = [code for code in wanted if code not in have]
            if missing:
                RolePermission.objects.bulk_create(
                    [RolePermission(role=role, permission=p) for p in Permission.objects.filter(code__in=missing)]
                )
                selectors.bump_rbac_version(organization.pk)
    return created, existing


@seeder("rbac", order=40)
def seed_rbac(ctx: SeedContext) -> SeedResult:
    services.sync_permissions()
    created = existing = 0
    for organization in Organization.objects.filter(is_active=True, code__in={a[0] for a in DEMO_ASSIGNMENTS.values()}):
        new, old = ensure_default_roles(organization)
        created, existing = created + new, existing + old
    for username, (org_code, role_code, mode, unit_code) in DEMO_ASSIGNMENTS.items():
        user = User.objects.filter(username=username).first()
        found = Organization.objects.filter(code=org_code).first()
        if user is None or found is None:
            continue
        organization = found
        if not OrganizationMembership.objects.filter(user=user, organization=organization).exists():
            org_services.add_membership(None, organization, user.pk, None)
        role = Role.objects.for_org(organization).get(code=role_code)
        unit = OrgUnit.objects.for_org(organization).filter(code=unit_code).first() if unit_code else None
        if RoleAssignment.objects.for_org(organization).filter(user=user, role=role, is_active=True).exists():
            existing += 1
            continue
        services.assign_role(
            _system_actor(),
            organization,
            {
                "user": user.pk,
                "role": role.pk,
                "scope_mode": mode,
                "org_unit": unit.pk if unit else None,
                "reason": "demo seed",
            },
        )
        created += 1
    for (
        username,
        org_code,
    ) in SHARED_MEMBERSHIPS.items():  # one person in two organizations (switcher, shared-user rules)
        user = User.objects.filter(username=username).first()
        other = Organization.objects.filter(code=org_code).first()
        if user is not None and other is not None:
            if not OrganizationMembership.objects.filter(user=user, organization=other).exists():
                org_services.add_membership(None, other, user.pk, False)
                created += 1
            else:
                existing += 1
    return SeedResult(created=created, existing=existing)


def _system_actor() -> User:
    """Assignments need a granter. The demo seed grants as the Super Admin account (bound by no can't-grant guard)."""
    return User.objects.get(username="superadmin")
