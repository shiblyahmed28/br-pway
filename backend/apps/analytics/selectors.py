"""Reads of analytics: which dashboard layout a person gets, and their reports (8.1, 8.3)."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from django.db.models import QuerySet, Sum

from core.accounts.models import User
from core.organizations.models import Organization
from core.rbac import selectors as rbac

from .models import ReportExecution, SavedDashboardLayout, SavedReport
from .reports import Column
from .widgets import Dashboard, default_layout


def saved_layout(organization: Organization, user: User, dashboard: str) -> SavedDashboardLayout | None:
    return SavedDashboardLayout.objects.for_org(organization).filter(dashboard=dashboard, user=user).first()


def role_layout(organization: Organization, user: User, dashboard: str) -> SavedDashboardLayout | None:
    """The default of one of the person's roles: of the first by name when several have one."""
    roles = [x.role_id for x in rbac.active_assignments_of(user, organization)]
    rows = SavedDashboardLayout.objects.for_org(organization).filter(dashboard=dashboard, role_id__in=roles)
    return rows.order_by("role__name_en", "role_id").first()


def layout_for(organization: Organization, user: User, dashboard: Dashboard) -> dict[str, Any]:
    """Own, else a role's, else the built-in one. A widget added since the layout was saved goes at the end; one that
    no longer exists is dropped."""
    own = saved_layout(organization, user, dashboard.code)
    found = own or role_layout(organization, user, dashboard.code)
    built_in = default_layout(dashboard)
    if found is None:
        return {"source": "default", "layout": built_in, "filters": {}}
    placed = [x for x in found.layout if x.get("code") in dashboard.widgets]
    have = {x["code"] for x in placed}
    bottom = max((x["y"] + x["h"] for x in placed), default=0)
    placed += [{**x, "y": x["y"] + bottom} for x in built_in if x["code"] not in have]
    return {"source": "user" if own else "role", "layout": placed, "filters": found.filters}


def report_summary(rows: Any, columns: Sequence[Column]) -> tuple[int, dict[str, Any]]:
    """How many rows the whole report has, and the sums of the columns that add up (not of one page)."""
    totalled = {c.key: c.source or c.key for c in columns if c.total}
    if isinstance(rows, list):
        return len(rows), {key: sum((r[s] or Decimal(0) for r in rows), Decimal(0)) for key, s in totalled.items()}
    queryset = getattr(rows, "queryset", rows)  # rows finished in Python still sum in the database
    wanted = {f"total_{key}": Sum(source) for key, source in totalled.items()}
    sums = queryset.aggregate(**wanted) if wanted else {}
    return rows.count(), {key: sums[f"total_{key}"] or Decimal(0) for key in totalled}


def executions(organization: Organization, user: User) -> QuerySet[ReportExecution]:
    return ReportExecution.objects.for_org(organization).filter(user=user)


def saved_reports(organization: Organization, user: User) -> QuerySet[SavedReport]:
    return SavedReport.objects.for_org(organization).filter(user=user).order_by("report_code", "name")
