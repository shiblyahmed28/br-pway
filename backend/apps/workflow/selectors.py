"""Reads of the approval engine."""

from __future__ import annotations

import uuid
from collections.abc import Collection

from django.db.models import Q, QuerySet

from apps.warehouses import selectors as warehouses
from apps.warehouses.models import Warehouse
from core.accounts.models import User
from core.organizations.models import Organization
from core.rbac.selectors import effective_scope

from . import registry
from .models import ApprovalInstance, ApprovalWorkflow, InstanceStatus


def workflows(organization: Organization) -> QuerySet[ApprovalWorkflow]:
    return ApprovalWorkflow.objects.for_org(organization).prefetch_related("steps__roles", "steps__users")


def warehouse(organization: Organization, pk: uuid.UUID) -> Warehouse | None:
    return warehouses.warehouses(organization).filter(pk=pk).first()


def reach(user: User, organization: Organization) -> Q:
    """The approvals whose document lies where the person may approve that kind of document. Q() of nothing when
    they may approve none."""
    found = Q(pk__in=())
    for kind in registry.all_types():
        scope = effective_scope(user, organization, kind.approve_permission)
        if not scope.granted:
            continue
        rows = Q(document_type=kind.code)
        if not scope.everything:
            rows &= Q(warehouse_id__in=scope.warehouse_ids)
        found |= rows
    return found


def inbox(user: User, organization: Organization) -> QuerySet[ApprovalInstance]:
    """What waits for this person, oldest first."""
    return (
        ApprovalInstance.objects.for_org(organization)
        .filter(reach(user, organization), status=InstanceStatus.PENDING, waiting_on__contains=[user.pk])
        .select_related("requester", "warehouse")
        .order_by("id")
    )


def visible(user: User, organization: Organization) -> QuerySet[ApprovalInstance]:
    """One's own requests, and those of the warehouses where one may approve that kind."""
    return (
        ApprovalInstance.objects.for_org(organization)
        .filter(reach(user, organization) | Q(requester=user))
        .select_related("requester", "warehouse", "workflow")
        .prefetch_related("actions__actor", "actions__delegated_to")
    )


def approved(organization: Organization, document_type: str, document_id: uuid.UUID, version: int) -> bool:
    return ApprovalInstance.objects.for_org(organization).filter(
        document_type=document_type, document_id=document_id, document_version=version,
        status=InstanceStatus.APPROVED,
    ).exists()  # fmt: skip


def pending(organization: Organization, document_type: str, document_id: uuid.UUID) -> ApprovalInstance | None:
    return (
        ApprovalInstance.objects.for_org(organization)
        .filter(document_type=document_type, document_id=document_id, status=InstanceStatus.PENDING)
        .first()
    )


def active_members(organization: Organization, ids: Collection[uuid.UUID]) -> set[uuid.UUID]:
    return set(
        User.objects.filter(
            pk__in=ids, is_active=True, memberships__organization=organization, memberships__is_active=True
        ).values_list("pk", flat=True)
    )
