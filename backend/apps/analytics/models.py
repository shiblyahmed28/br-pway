"""Saved dashboard layouts (8.1). The dashboards and their widgets are registered in code (`widgets.py`, D-073)."""

from __future__ import annotations

from django.db import models
from django.db.models import Q

from core.common.models import BaseModel, OrgOwnedModel


class SavedDashboardLayout(BaseModel, OrgOwnedModel):
    """Of one person (`user`) or the default of one role (`role`), never both."""

    dashboard = models.CharField(max_length=40)
    user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    role = models.ForeignKey("rbac.Role", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    layout = models.JSONField(default=list)  # [{code, x, y, w, h, hidden}]
    filters = models.JSONField(default=dict)  # {days, warehouses, category}

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(user__isnull=False, role__isnull=True) | Q(user__isnull=True, role__isnull=False),
                name="analytics_layout_user_or_role",
            ),
            models.UniqueConstraint(
                fields=["organization", "dashboard", "user"],
                condition=Q(user__isnull=False),
                name="analytics_layout_one_per_user",
            ),
            models.UniqueConstraint(
                fields=["organization", "dashboard", "role"],
                condition=Q(role__isnull=False),
                name="analytics_layout_one_per_role",
            ),
        ]
