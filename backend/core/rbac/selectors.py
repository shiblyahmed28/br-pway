"""Reads for RBAC, including `effective_scope`, the one function that answers every access question (D-008).

Caching: the whole `permission -> scope` map of one (user, organization) is computed with three queries and kept (a) for
the rest of the request and (b) in the Django cache under `rbac:<org>:<version>:<user>:<day>`. Any change to roles,
assignments or the unit tree replaces `rbac_version:<org>`, which orphans every cached map of the organization, so a
change is visible on the very next call.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection
from contextvars import ContextVar
from datetime import date
from typing import Any

from django.core.cache import cache
from django.db.models import Q, QuerySet
from django.utils import timezone

from core.accounts.models import User
from core.organizations.models import Organization, OrganizationMembership, OrgUnit

from .models import Permission, Role, RoleAssignment, RolePermission, ScopeMode, ScopeType
from .scope import EVERYTHING, NO_ACCESS, Scope

CACHE_SECONDS = 24 * 60 * 60  # the key also holds the day: date-bounded assignments flip at midnight

# The per-request memo (reset by `RbacRequestCacheMiddleware`); None outside a request (Celery, management commands).
_request_memo: ContextVar[dict[tuple[uuid.UUID, uuid.UUID], dict[str, Scope]] | None] = ContextVar(
    "rbac_request_memo", default=None
)


def _org_id(organization: Organization | uuid.UUID) -> uuid.UUID:
    return organization.pk if isinstance(organization, Organization) else organization


# ---------------------------------------------------------------- versions
def _version_key(org_id: uuid.UUID) -> str:
    return f"rbac_version:{org_id}"


def rbac_version(organization: Organization | uuid.UUID) -> str:
    org_id = _org_id(organization)
    version = cache.get(_version_key(org_id))
    if version is None:
        version = uuid.uuid4().hex
        cache.add(_version_key(org_id), version, None)
        version = cache.get(_version_key(org_id)) or version
    return str(version)


def bump_rbac_version(organization: Organization | uuid.UUID) -> None:
    """Invalidate every cached scope of the organization (and the current request's memo)."""
    cache.set(_version_key(_org_id(organization)), uuid.uuid4().hex, None)
    memo = _request_memo.get()
    if memo is not None:
        memo.clear()


# ---------------------------------------------------------------- scope resolution
def unit_with_descendants(organization_id: uuid.UUID, unit_id: uuid.UUID) -> frozenset[uuid.UUID]:
    """The unit and all active units below it (empty when the unit itself is inactive or not in the organization)."""
    rows = list(OrgUnit.objects.filter(organization_id=organization_id, is_active=True).values_list("id", "parent_id"))
    children: dict[uuid.UUID | None, list[uuid.UUID]] = {}
    known = set()
    for pk, parent in rows:
        children.setdefault(parent, []).append(pk)
        known.add(pk)
    if unit_id not in known:
        return frozenset()
    found, stack = set(), [unit_id]
    while stack:
        current = stack.pop()
        if current not in found:
            found.add(current)
            stack.extend(children.get(current, []))
    return frozenset(found)


def scope_of_assignment(
    organization_id: uuid.UUID, scope_mode: str, org_unit_id: uuid.UUID | None, role: Role
) -> Scope:
    """The scope a (mode, unit) pair gives with this role's defaults (effective access and the can't-grant guard)."""
    if scope_mode == ScopeMode.INHERIT:
        scope_mode, org_unit_id = str(role.default_scope_type), role.default_org_unit_id
    if scope_mode == ScopeType.ORGANIZATION:
        return EVERYTHING
    if scope_mode == ScopeType.ORG_UNIT:
        units = unit_with_descendants(organization_id, org_unit_id) if org_unit_id else frozenset()
        return Scope(granted=True, org_unit_ids=units)
    # WAREHOUSES: the permission is held; the warehouse list arrives with 4.2. NONE: held, nothing in reach.
    return Scope(granted=True)  # FUTURE(4.2): warehouse_ids from RoleWarehouseScope / RoleAssignmentWarehouse


def _compute_map(user: User, organization_id: uuid.UUID, today: date) -> dict[str, Scope]:
    # A deactivated membership grants nothing, in a request or in a job (reactivating it brings the assignments back).
    if not OrganizationMembership.objects.filter(user=user, organization_id=organization_id, is_active=True).exists():
        return {}
    assignments = (
        RoleAssignment.objects.filter(organization_id=organization_id, user=user, is_active=True, role__is_active=True)
        .filter(Q(valid_from__isnull=True) | Q(valid_from__lte=today))
        .filter(Q(valid_to__isnull=True) | Q(valid_to__gte=today))
        .select_related("role")
    )
    by_role: dict[uuid.UUID, list[Scope]] = {}
    for assignment in assignments:
        scope = scope_of_assignment(organization_id, assignment.scope_mode, assignment.org_unit_id, assignment.role)
        by_role.setdefault(assignment.role_id, []).append(scope)
    if not by_role:
        return {}
    result: dict[str, Scope] = {}
    pairs = RolePermission.objects.filter(role_id__in=by_role, permission__is_active=True).values_list(
        "role_id", "permission__code"
    )
    for role_id, code in pairs:
        for scope in by_role[role_id]:
            result[code] = result[code].union(scope) if code in result else scope
    return result


def permission_map(user: User, organization: Organization | uuid.UUID) -> dict[str, Scope]:
    """Every permission the user holds in the organization with its scope (union over active assignments)."""
    org_id = _org_id(organization)
    memo = _request_memo.get()
    if memo is not None and (org_id, user.pk) in memo:
        return memo[(org_id, user.pk)]
    today = timezone.localdate()
    key = f"rbac:{org_id}:{rbac_version(org_id)}:{user.pk}:{today.isoformat()}"
    cached = cache.get(key)
    if cached is not None:
        result = {code: Scope.from_dict(data) for code, data in cached.items()}
    else:
        result = _compute_map(user, org_id, today) if user.is_active else {}
        cache.set(key, {code: scope.to_dict() for code, scope in result.items()}, CACHE_SECONDS)
    if memo is not None:
        memo[(org_id, user.pk)] = result
    return result


def effective_scope(user: User, organization: Organization | uuid.UUID, permission: str) -> Scope:
    """What `permission` reaches for `user` in `organization`: the union over all their active assignments whose role
    has it. A super admin reaches everything. `granted=False` -> 403; an object outside the scope -> 404."""
    if user.is_active and user.is_super_admin:
        return EVERYTHING
    return permission_map(user, organization).get(permission, NO_ACCESS)


def has_permission(user: User, organization: Organization | uuid.UUID, permission: str) -> bool:
    return effective_scope(user, organization, permission).granted


# ---------------------------------------------------------------- lists
def permissions() -> QuerySet[Permission]:
    return Permission.objects.filter(is_active=True)


def roles(organization: Organization | uuid.UUID) -> QuerySet[Role]:
    return Role.objects.for_org(organization).select_related("default_org_unit")


def role_permission_codes(role: Role) -> list[str]:
    return sorted(RolePermission.objects.filter(role=role).values_list("permission__code", flat=True))


def assignments(organization: Organization | uuid.UUID) -> QuerySet[RoleAssignment]:
    return RoleAssignment.objects.for_org(organization).select_related("user", "role", "org_unit")


def active_assignments_of(user: User, organization: Organization | uuid.UUID) -> QuerySet[RoleAssignment]:
    return assignments(organization).filter(user=user, is_active=True)


def user_ids_with_role(
    organization: Organization | uuid.UUID, role_id: uuid.UUID
) -> QuerySet[RoleAssignment, uuid.UUID]:
    """Ids of the users who hold the role (an active assignment) in the organization."""
    return assignments(organization).filter(role_id=role_id, is_active=True).values_list("user_id", flat=True)


def user_ids_with_role_in_scope(
    organization_id: uuid.UUID,
    role_codes: Collection[str],
    *,
    org_unit_id: uuid.UUID | None = None,
    warehouse_id: uuid.UUID | None = None,
    warehouse_assignments_only: bool = False,
) -> set[uuid.UUID]:
    """Ids of the users who hold one of the roles today with a scope that reaches the given warehouse or unit (with
    neither given: who hold one of the roles at all). Used to choose notification recipients.

    `warehouse_assignments_only` leaves out organization-wide holders: only people assigned to the warehouse itself.
    """
    today = timezone.localdate()
    held = (
        RoleAssignment.objects.filter(
            organization_id=organization_id,
            is_active=True,
            role__is_active=True,
            role__code__in=role_codes,
            user__is_active=True,
        )
        .filter(Q(valid_from__isnull=True) | Q(valid_from__lte=today))
        .filter(Q(valid_to__isnull=True) | Q(valid_to__gte=today))
        .select_related("role")
    )
    found: set[uuid.UUID] = set()
    for assignment in held:
        scope = scope_of_assignment(organization_id, assignment.scope_mode, assignment.org_unit_id, assignment.role)
        if warehouse_id is not None:
            reaches = warehouse_id in scope.warehouse_ids or (scope.everything and not warehouse_assignments_only)
        elif org_unit_id is not None:
            reaches = scope.includes_unit(org_unit_id)
        else:
            reaches = True
        if reaches:
            found.add(assignment.user_id)
    return found


def permission_payload(user: User, organization: Organization | uuid.UUID) -> list[dict[str, Any]]:
    """What the user may do in the organization, with the scope of each permission (for `/me/`, `useCan`, effective
    access screens). A super admin holds every registered permission everywhere."""
    from . import registry

    if user.is_active and user.is_super_admin:
        held = dict.fromkeys(registry.codes(), EVERYTHING)
    else:
        held = {code: scope for code, scope in permission_map(user, organization).items() if scope.granted}
    names = {p.code: p for p in Permission.objects.filter(code__in=held)}
    return [
        {
            "code": code,
            "name_en": names[code].name_en if code in names else "",
            "name_bn": names[code].name_bn if code in names else "",
            "is_sensitive": names[code].is_sensitive if code in names else False,
            "everything": scope.everything,
            "org_unit_ids": sorted(scope.org_unit_ids, key=str),
            "warehouse_ids": sorted(scope.warehouse_ids, key=str),
        }
        for code, scope in sorted(held.items())
    ]
