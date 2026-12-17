"""Reads of the audit app.

Audit entries belong to an organization and carry the unit of their object. Login events and sessions belong to a
person: an administrator reaches them through the members of the active organization that their scope reaches, minus
super admins and minus people who also belong to another organization (their sign-ins are not this organization's
business; only a super admin sees them).
"""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import QuerySet

from core.accounts import selectors as account_selectors
from core.accounts.models import User
from core.organizations import selectors as org_selectors
from core.organizations.models import Organization
from core.rbac.scope import Scope

from .models import ApiSession, AuditLog, LoginEvent


def audit_logs(organization: Organization) -> QuerySet[AuditLog]:
    """Entries of one organization. The view narrows them to the caller's units (`scope_field = "org_unit_id"`)."""
    return AuditLog.objects.for_org(organization)


def visible_person_ids(actor: User, organization: Organization, scope: Scope) -> QuerySet[User, uuid.UUID]:
    people: QuerySet[Any] = account_selectors.users_of(organization)
    if not scope.everything:
        people = people.filter(profile__org_unit_id__in=scope.org_unit_ids)
    if not actor.is_super_admin:
        people = people.filter(is_super_admin=False).exclude(
            pk__in=org_selectors.user_ids_with_membership_elsewhere(organization)
        )
    return people.values_list("id", flat=True)


def login_events(actor: User, organization: Organization, scope: Scope) -> QuerySet[LoginEvent]:
    return LoginEvent.objects.filter(user_id__in=visible_person_ids(actor, organization, scope))


def sessions(actor: User, organization: Organization, scope: Scope) -> QuerySet[ApiSession]:
    return ApiSession.objects.filter(user_id__in=visible_person_ids(actor, organization, scope)).select_related("user")


def open_only(queryset: QuerySet[ApiSession]) -> QuerySet[ApiSession]:
    return queryset.filter(ended_at__isnull=True)


def own_sessions(user: User) -> QuerySet[ApiSession]:
    return ApiSession.objects.filter(user=user).select_related("user")


def own_login_events(user: User) -> QuerySet[LoginEvent]:
    return LoginEvent.objects.filter(user=user)
