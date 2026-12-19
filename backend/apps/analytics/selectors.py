"""Reads of the dashboards (8.1): which layout a person gets."""

from __future__ import annotations

from typing import Any

from core.accounts.models import User
from core.organizations.models import Organization
from core.rbac import selectors as rbac

from .models import SavedDashboardLayout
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
