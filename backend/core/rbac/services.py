"""Writes for RBAC: roles and scoped assignments. Every change bumps the organization's scope version so the next
`effective_scope` call sees it.

The guards (D-008): nobody edits their own assignments; a granter must hold every permission of the role, in a scope
that contains the scope being granted. A super admin is not bound by the second guard. Audit: `core.audit` in the same
transaction as the change; domain events `rbac.*` after commit.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from core.accounts.models import User
from core.audit import services as audit
from core.common import events
from core.common.exceptions import ConflictError, PermissionDeniedError, ValidationFailed
from core.organizations.models import Organization, OrganizationMembership, OrgUnit

from . import registry, selectors
from .models import Permission, Role, RoleAssignment, RolePermission, ScopeMode, ScopeType
from .scope import Scope

ROLE_CODE_MAX = 50
ROLE_AUDITED = ("code", "name_en", "name_bn", "description", "default_scope_type", "default_org_unit", "is_active")
ASSIGNMENT_AUDITED = ("user", "role", "scope_mode", "org_unit", "valid_from", "valid_to", "reason", "is_active")


def _role_state(role: Role) -> dict[str, Any]:
    return {**audit.snapshot(role, ROLE_AUDITED), "permissions": selectors.role_permission_codes(role)}


def _audit_assignment(actor: User, action: str, assignment: RoleAssignment, before: dict[str, Any]) -> None:
    profile = getattr(assignment.user, "profile", None)
    audit.record(
        actor,
        f"rbac.assignment.{action}",
        assignment,
        audit.diff(before, audit.snapshot(assignment, ASSIGNMENT_AUDITED)),
        org_unit_id=profile.org_unit_id if profile else None,
    )


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def _uuid(value: Any) -> uuid.UUID:
    """A UUID from a UUID or string; anything else becomes a UUID that matches no row."""
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except ValueError:
        return uuid.UUID(int=0)


def _changed(name: str, actor: User | None, organization_id: uuid.UUID, **payload: Any) -> None:
    """Invalidate cached scopes now and again after commit (a concurrent request may have re-cached old data), then tell
    the rest of the system."""
    selectors.bump_rbac_version(organization_id)
    transaction.on_commit(lambda: selectors.bump_rbac_version(organization_id))
    events.publish(name, actor_id=getattr(actor, "pk", None), organization_id=organization_id, **payload)


# ---------------------------------------------------------------- permissions
@transaction.atomic
def sync_permissions() -> tuple[int, int, int]:
    """Copy the code registry into the table. Returns (created, updated, deactivated)."""
    created = updated = 0
    seen = set()
    for module, definition in registry.definitions():
        seen.add(definition.code)
        values = {
            "module": module,
            "name_en": definition.name_en,
            "name_bn": definition.name_bn,
            "description": definition.description,
            "alias": definition.alias,
            "is_sensitive": definition.sensitive,
            "is_active": True,
        }
        permission, was_created = Permission.objects.get_or_create(code=definition.code, defaults=values)
        if was_created:
            created += 1
        elif any(getattr(permission, name) != value for name, value in values.items()):
            for name, value in values.items():
                setattr(permission, name, value)
            permission.save()
            updated += 1
    gone = Permission.objects.filter(is_active=True).exclude(code__in=seen)
    deactivated = gone.count()
    gone.update(is_active=False)
    return created, updated, deactivated


# ---------------------------------------------------------------- roles
def _role_permissions(codes: list[str]) -> list[Permission]:
    codes = sorted(set(codes))
    unknown = [code for code in codes if not registry.is_registered(code)]
    if unknown:
        raise _invalid("permissions", f"Unknown permission: {unknown[0]}", f"অজানা অনুমতি: {unknown[0]}", "unknown")
    found = {p.code: p for p in Permission.objects.filter(code__in=codes, is_active=True)}
    missing = [code for code in codes if code not in found]
    if missing:  # registered in code but `sync_permissions` has not run yet
        sync_permissions()
        found = {p.code: p for p in Permission.objects.filter(code__in=codes, is_active=True)}
    return [found[code] for code in codes]


def _guard_role_permissions(actor: User | None, organization: Organization, permissions: list[Permission]) -> None:
    """An editor cannot put a permission into a role that they do not hold themselves (anywhere in the organization).
    The system (seeders) and super admins are not bound."""
    if actor is None or actor.is_super_admin:
        return
    for permission in permissions:
        if not selectors.effective_scope(actor, organization, permission.code).granted:
            raise PermissionDeniedError(
                f"You cannot give {permission.code} to a role: you do not hold it yourself.",
                message_bn=f"আপনি {permission.code} কোনো ভূমিকায় দিতে পারবেন না: এটি আপনার নিজের নেই।",
                code="cannot_grant",
            )


def _guard_role_reach(actor: User | None, role: Role, codes: list[str], *, existing: bool = True) -> None:
    """Phase 1 review B1. Editing a role changes what everybody who holds it can do, so the editor needs the same
    standing as a granter: every permission of the resulting role, in a scope containing everything the role reaches
    (its default and each active assignment). Nobody edits a role they hold themselves."""
    if actor is None or actor.is_super_admin:
        return
    organization = role.organization
    assignments = (
        list(RoleAssignment.objects.for_org(organization).filter(role=role, is_active=True)) if existing else []
    )
    if any(a.user_id == actor.pk for a in assignments):
        raise PermissionDeniedError(
            "You cannot change a role you hold yourself.",
            message_bn="নিজের ভূমিকা পরিবর্তন করা যাবে না।",
            code="self_assignment",
        )
    reach = [selectors.scope_of_assignment(organization.pk, ScopeMode.INHERIT, None, role)]
    reach += [selectors.scope_of_assignment(organization.pk, a.scope_mode, a.org_unit_id, role) for a in assignments]
    for code in codes:
        held = selectors.effective_scope(actor, organization, code)
        if not all(held.contains(target) for target in reach):
            raise PermissionDeniedError(
                f"You cannot change this role: you do not hold {code} in every scope the role reaches.",
                message_bn=f"আপনি এই ভূমিকা পরিবর্তন করতে পারবেন না: ভূমিকার সব পরিসরে {code} আপনার নেই।",
                code="cannot_grant",
            )


def _validate_scope(
    organization: Organization, scope_type: str, unit_id: uuid.UUID | None, field: str
) -> OrgUnit | None:
    if scope_type not in ScopeType.values:
        raise _invalid(field, "Unknown scope type.", "অজানা পরিসরের ধরন।")
    if scope_type != ScopeType.ORG_UNIT or not unit_id:
        return None  # an ORG_UNIT role without a default unit takes the unit from each assignment
    unit = OrgUnit.objects.filter(organization=organization, pk=unit_id, is_active=True).first()
    if unit is None:
        raise _invalid("default_org_unit", "Organization unit not found.", "সাংগঠনিক ইউনিট পাওয়া যায়নি।", "not_found")
    return unit


@transaction.atomic
def create_role(
    actor: User | None, organization: Organization, data: dict[str, Any], *, is_system: bool = False
) -> Role:
    code = str(data.get("code", "")).strip().upper()
    if not code or len(code) > ROLE_CODE_MAX:
        raise _invalid("code", "Role code is required (up to 50 characters).", "ভূমিকার কোড আবশ্যক।", "required")
    if not str(data.get("name_en", "")).strip():
        raise _invalid("name_en", "Name is required.", "নাম আবশ্যক।", "required")
    if Role.objects.for_org(organization).filter(code=code).exists():
        raise _invalid("code", "This role code is already used.", "এই কোডটি ইতিমধ্যে ব্যবহৃত।", "duplicate")
    scope_type = data.get("default_scope_type", ScopeType.NONE)
    unit = _validate_scope(organization, scope_type, data.get("default_org_unit"), "default_scope_type")
    permissions = _role_permissions(list(data.get("permissions", [])))
    _guard_role_permissions(actor, organization, permissions)
    draft = Role(organization=organization, default_scope_type=scope_type, default_org_unit=unit)
    _guard_role_reach(actor, draft, [p.code for p in permissions], existing=False)
    role = Role.objects.create(
        organization=organization,
        code=code,
        name_en=str(data["name_en"]).strip(),
        name_bn=str(data.get("name_bn", "")).strip(),
        description=str(data.get("description", "")).strip(),
        is_system=is_system,
        default_scope_type=scope_type,
        default_org_unit=unit,
        created_by=actor,
        updated_by=actor,
    )
    RolePermission.objects.bulk_create([RolePermission(role=role, permission=p, created_by=actor) for p in permissions])
    audit.record(actor, "rbac.role.created", role, audit.diff({}, _role_state(role)))
    _changed("rbac.role.created", actor, organization.pk, role_id=role.pk)
    return role


@transaction.atomic
def update_role(actor: User, role: Role, data: dict[str, Any]) -> Role:
    """Edit names, scope and permissions. The code never changes. Editing permissions marks a seeded role customized."""
    state_before = _role_state(role)
    before = selectors.role_permission_codes(role)
    _guard_role_reach(actor, role, before)  # what the role reaches today
    for name in ("name_en", "name_bn", "description"):
        if name in data:
            setattr(role, name, str(data[name]).strip())
    if not role.name_en:
        raise _invalid("name_en", "Name is required.", "নাম আবশ্যক।", "required")
    if "default_scope_type" in data or "default_org_unit" in data:
        scope_type = data.get("default_scope_type", role.default_scope_type)
        unit = _validate_scope(
            role.organization, scope_type, data.get("default_org_unit", role.default_org_unit_id), "default_scope_type"
        )
        role.default_scope_type, role.default_org_unit = scope_type, unit
    if "permissions" in data:
        wanted = _role_permissions(list(data["permissions"]))
        current = {rp.permission_id: rp for rp in RolePermission.objects.filter(role=role)}
        keep = {p.pk for p in wanted}
        _guard_role_permissions(actor, role.organization, [p for p in wanted if p.pk not in current])
        RolePermission.objects.filter(role=role).exclude(permission_id__in=keep).delete()
        RolePermission.objects.bulk_create(
            [RolePermission(role=role, permission=p, created_by=actor) for p in wanted if p.pk not in current]
        )
        role.is_customized = True
    _guard_role_reach(actor, role, selectors.role_permission_codes(role))  # and what it will reach afterwards
    role.updated_by = actor
    role.save()
    audit.record(actor, "rbac.role.updated", role, audit.diff(state_before, _role_state(role)))
    _changed("rbac.role.updated", actor, role.organization_id, role_id=role.pk)
    return role


@transaction.atomic
def set_role_active(actor: User, role: Role, active: bool) -> Role:
    """Roles are deactivated, never deleted. A deactivated role grants nothing to the users who hold it."""
    _guard_role_reach(actor, role, selectors.role_permission_codes(role))
    before = {"is_active": role.is_active}
    role.is_active = active
    role.updated_by = actor
    role.save()
    action = "rbac.role.activated" if active else "rbac.role.deactivated"
    audit.record(actor, action, role, audit.diff(before, {"is_active": active}))
    _changed("rbac.role.activated" if active else "rbac.role.deactivated", actor, role.organization_id, role_id=role.pk)
    return role


# ---------------------------------------------------------------- assignments
def _resolve_target(organization: Organization, role: Role, data: dict[str, Any]) -> tuple[str, OrgUnit | None]:
    mode = data.get("scope_mode", ScopeMode.INHERIT)
    if mode not in ScopeMode.values:
        raise _invalid("scope_mode", "Unknown scope mode.", "অজানা পরিসর মোড।")
    unit = None
    if mode == ScopeMode.ORG_UNIT:
        unit_id = data.get("org_unit")
        unit = (
            OrgUnit.objects.filter(organization=organization, pk=unit_id, is_active=True).first() if unit_id else None
        )
        if unit is None:
            raise _invalid("org_unit", "Choose an organization unit.", "একটি সাংগঠনিক ইউনিট বেছে নিন।", "required")
    elif data.get("org_unit"):
        raise _invalid(
            "org_unit", "An organization unit only fits scope mode ORG_UNIT.", "ইউনিট শুধু ORG_UNIT মোডে প্রযোজ্য।"
        )
    if mode == ScopeMode.INHERIT and role.default_scope_type == ScopeType.ORG_UNIT and not role.default_org_unit_id:
        raise _invalid("scope_mode", "The role has no default unit.", "ভূমিকার ডিফল্ট ইউনিট নেই।")
    return mode, unit


def _check_dates(valid_from: date | None, valid_to: date | None) -> None:
    if valid_from and valid_to and valid_to < valid_from:
        raise _invalid("valid_to", "The end date is before the start date.", "শেষ তারিখ শুরুর তারিখের আগে।", "range")


def _guard_grant(actor: User, organization: Organization, role: Role, target: Scope) -> None:
    """The can't-grant guard: the actor must hold every permission of the role, in a scope that contains `target`."""
    if actor.is_super_admin:
        return
    for code in selectors.role_permission_codes(role):
        if not selectors.effective_scope(actor, organization, code).contains(target):
            raise PermissionDeniedError(
                f"You cannot grant {code} in this scope: you do not hold it there yourself.",
                message_bn=f"আপনি এই পরিসরে {code} প্রদান করতে পারবেন না: এটি আপনার নিজের নেই।",
                code="cannot_grant",
            )


def guard_manage_user(actor: User, organization: Organization, target: User) -> None:
    """Phase 1 review B2. Rewriting a person (e-mail, reset, deactivation) is a way to become them, so the actor
    must be able to grant everything the person holds in this organization."""
    if actor.is_super_admin or actor.pk == target.pk:
        return
    for assignment in selectors.active_assignments_of(target, organization):
        target_scope = selectors.scope_of_assignment(
            organization.pk, assignment.scope_mode, assignment.org_unit_id, assignment.role
        )
        _guard_grant(actor, organization, assignment.role, target_scope)


def _guard_not_self(actor: User, target_user: User) -> None:
    if actor.pk == target_user.pk:
        raise PermissionDeniedError(
            "You cannot change your own role assignments.",
            message_bn="নিজের ভূমিকা প্রদান পরিবর্তন করা যাবে না।",
            code="self_assignment",
        )


@transaction.atomic
def assign_role(actor: User, organization: Organization, data: dict[str, Any]) -> RoleAssignment:
    user = User.objects.filter(pk=_uuid(data.get("user")), is_active=True).first()
    member = (
        user is not None
        and OrganizationMembership.objects.filter(user=user, organization=organization, is_active=True).exists()
    )
    if user is None or not member:  # also covers a user of another organization: not found, not "forbidden"
        raise _invalid(
            "user", "User not found in this organization.", "এই প্রতিষ্ঠানে ব্যবহারকারী পাওয়া যায়নি।", "not_found"
        )
    _guard_not_self(actor, user)
    role = Role.objects.for_org(organization).filter(pk=_uuid(data.get("role")), is_active=True).first()
    if role is None:
        raise _invalid("role", "Role not found.", "ভূমিকা পাওয়া যায়নি।", "not_found")
    mode, unit = _resolve_target(organization, role, data)
    valid_from, valid_to = data.get("valid_from"), data.get("valid_to")
    _check_dates(valid_from, valid_to)
    target = selectors.scope_of_assignment(organization.pk, mode, unit.pk if unit else None, role)
    _guard_grant(actor, organization, role, target)
    duplicate = RoleAssignment.objects.for_org(organization).filter(
        user=user, role=role, scope_mode=mode, org_unit=unit, is_active=True, valid_from=valid_from, valid_to=valid_to
    )
    if duplicate.exists():
        raise ConflictError(
            "The user already has this role with the same scope.", message_bn="ব্যবহারকারীর এই ভূমিকা একই পরিসরে আছে।"
        )
    assignment = RoleAssignment.objects.create(
        organization=organization,
        user=user,
        role=role,
        scope_mode=mode,
        org_unit=unit,
        valid_from=valid_from,
        valid_to=valid_to,
        granted_by=actor,
        reason=str(data.get("reason", "")).strip()[:300],
        created_by=actor,
        updated_by=actor,
    )
    _audit_assignment(actor, "created", assignment, {})
    _changed("rbac.assignment.created", actor, organization.pk, assignment_id=assignment.pk, user_id=user.pk)
    return assignment


@transaction.atomic
def update_assignment(actor: User, assignment: RoleAssignment, data: dict[str, Any]) -> RoleAssignment:
    """Change validity dates, reason or scope. Not your own, and not beyond what you could grant."""
    _guard_not_self(actor, assignment.user)
    if not assignment.is_active:
        raise ConflictError("The assignment was revoked.", message_bn="প্রদানটি প্রত্যাহার করা হয়েছে।", code="revoked")
    organization = assignment.organization
    before = audit.snapshot(assignment, ASSIGNMENT_AUDITED)
    if "scope_mode" in data or "org_unit" in data:
        mode, unit = _resolve_target(
            organization,
            assignment.role,
            {
                "scope_mode": data.get("scope_mode", assignment.scope_mode),
                "org_unit": data.get("org_unit", assignment.org_unit_id),
            },
        )
        assignment.scope_mode, assignment.org_unit = mode, unit
    for name in ("valid_from", "valid_to"):
        if name in data:
            setattr(assignment, name, data[name])
    _check_dates(assignment.valid_from, assignment.valid_to)
    if "reason" in data:
        assignment.reason = str(data["reason"]).strip()[:300]
    target = selectors.scope_of_assignment(
        organization.pk, assignment.scope_mode, assignment.org_unit_id, assignment.role
    )
    _guard_grant(actor, organization, assignment.role, target)
    assignment.updated_by = actor
    assignment.save()
    _audit_assignment(actor, "updated", assignment, before)
    _changed("rbac.assignment.updated", actor, organization.pk, assignment_id=assignment.pk, user_id=assignment.user_id)
    return assignment


@transaction.atomic
def revoke_assignment(actor: User, assignment: RoleAssignment) -> RoleAssignment:
    _guard_not_self(actor, assignment.user)
    if not assignment.is_active:
        return assignment
    organization = assignment.organization
    target = selectors.scope_of_assignment(
        organization.pk, assignment.scope_mode, assignment.org_unit_id, assignment.role
    )
    _guard_grant(actor, organization, assignment.role, target)  # you can only take away what you could give
    before = audit.snapshot(assignment, ASSIGNMENT_AUDITED)
    assignment.is_active = False
    assignment.revoked_at = timezone.now()
    assignment.revoked_by = actor
    assignment.updated_by = actor
    assignment.save()
    _audit_assignment(actor, "revoked", assignment, before)
    _changed("rbac.assignment.revoked", actor, organization.pk, assignment_id=assignment.pk, user_id=assignment.user_id)
    return assignment
