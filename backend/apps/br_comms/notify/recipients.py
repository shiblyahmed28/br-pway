"""Who an event goes to. Pure reads: kinds in, people out (docs/modules/br_comms.md).

| kind | the people |
|---|---|
| ACTOR | the person who did it |
| SUBJECT | the person the event is about (`subject_user_id` in the context): the new user, the one given a role |
| REQUESTER | the person who asked (`requester_user_id`) |
| APPROVER | the people who must act now (`approver_user_ids`; the approval step assignees the caller resolved) |
| OFFICE_POST:<post> | holders of that post in the event's office (and in `extra_office_ids`) |
| SCOPE_POST:<post> | holders of that post, anywhere, whose scope for that role includes the office |
| ADMIN | holders of the BR-ADMIN role, and super admins |
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from apps.br_org import holders as org_holders
from apps.br_org import selectors as org_selectors
from apps.br_org.models import BrRoleProfile, Office
from core.accounts.models import User
from core.organizations.models import Organization
from core.rbac import selectors as rbac_selectors
from core.rbac.models import RoleAssignment

ADMIN_ROLE_CODE = "BR-ADMIN"


def _users(ids: Iterable[Any]) -> list[User]:
    clean = {uuid.UUID(str(value)) for value in ids if value}
    return list(User.objects.filter(pk__in=clean, is_active=True)) if clean else []


def _holders(organization: Organization, role_filter: dict[str, Any]) -> set[uuid.UUID]:
    return set(
        RoleAssignment.objects.filter(
            organization=organization, is_active=True, user__is_active=True, **role_filter
        ).values_list("user_id", flat=True)
    )


def _offices(office: Office | None, context: dict[str, Any]) -> list[Office]:
    found = [office] if office is not None else []
    extra = context.get("extra_office_ids") or []
    if extra:
        found += list(Office.objects.filter(pk__in=[uuid.UUID(str(i)) for i in extra]))
    return found


def _office_post(organization: Organization, post: str, offices: list[Office]) -> list[User]:
    """Who holds the post in these offices now (`br_org/holders.py`: an acting person instead of the absent one)."""
    ids = {pk for office in offices for pk in org_holders.holder_ids(office, [post])}
    return [u for u in _users(ids) if _is_member(u, organization)]


def _scope_post(organization: Organization, post: str, offices: list[Office]) -> list[User]:
    """Holders of `post` (any office) whose scope, counting only the roles of that post, includes one of `offices`."""
    wanted = {office.pk for office in offices}
    found: dict[uuid.UUID, User] = {}
    for profile in BrRoleProfile.objects.filter(post=post, office__organization=organization).select_related("office"):
        for user in org_holders.holders(profile.office, post):
            if user.pk not in found and _reaches(user, organization, post, wanted):
                found[user.pk] = user
    return list(found.values())


def _reaches(user: User, organization: Organization, post: str, wanted: set[uuid.UUID]) -> bool:
    scope = None
    for role, role_scope in rbac_selectors.role_scopes(user, organization):
        profile = getattr(role, "br_profile", None)
        if profile is not None and profile.post == post:
            scope = role_scope if scope is None else scope.union(role_scope)
    return scope is not None and org_selectors.offices_in_scope(organization, scope).filter(pk__in=wanted).exists()


def _is_member(user: User, organization: Organization) -> bool:
    return bool(rbac_selectors.role_scopes(user, organization))


def admins(organization: Organization) -> list[User]:
    ids = _holders(organization, {"role__code": ADMIN_ROLE_CODE})
    ids |= set(User.objects.filter(is_super_admin=True, is_active=True).values_list("pk", flat=True))
    return _users(ids)


def resolve(
    kind: str,
    *,
    organization: Organization,
    office: Office | None,
    actor: User | None,
    context: dict[str, Any],
) -> list[User]:
    """The people `kind` means for this event. Unknown or empty = nobody (never an error: a matrix row may point at a
    post nobody holds yet)."""
    if kind == "ACTOR":
        return [actor] if actor is not None and actor.is_active else []
    if kind == "SUBJECT":
        return _users([context.get("subject_user_id")])
    if kind == "REQUESTER":
        return _users([context.get("requester_user_id")])
    if kind == "APPROVER":
        return _users(context.get("approver_user_ids") or [])
    if kind == "ADMIN":
        return admins(organization)
    name, _, post = kind.partition(":")
    offices = _offices(office, context)
    if not offices or not post:
        return []
    if name == "OFFICE_POST":
        return _office_post(organization, post, offices)
    if name == "SCOPE_POST":
        return _scope_post(organization, post, offices)
    return []
