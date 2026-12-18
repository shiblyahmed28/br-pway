"""Reads of the inventory app. Every query starts from the organization (invariant 11)."""

from __future__ import annotations

from django.db.models import QuerySet

from core.organizations.models import Organization

from .models import AdjustmentReason, InventoryStatus


def statuses(organization: Organization) -> QuerySet[InventoryStatus]:
    return InventoryStatus.objects.for_org(organization)


def status_by_code(organization: Organization, code: str) -> InventoryStatus | None:
    return statuses(organization).filter(code=code).first()


def adjustment_reasons(organization: Organization, *, active_only: bool = True) -> QuerySet[AdjustmentReason]:
    rows = AdjustmentReason.objects.for_org(organization)
    return rows.filter(is_active=True) if active_only else rows
