"""Inventory statuses and adjustment reasons: the two small lists an organization can extend (5.1).

A status says what condition a stock balance is in. `counts_as_stock` decides whether it is part of what the
organization owns (a LOST or DISPOSED balance is not), `available_for_issue` whether it can be issued or reserved.
The eight system statuses exist in every organization and keep their code; an organization may add more.
"""

from __future__ import annotations

from django.db import models
from django.db.models import Q

from core.common.models import BaseModel, OrgOwnedModel, SoftDeleteModel


class StatusCode(models.TextChoices):
    AVAILABLE = "AVAILABLE", "Available"
    IN_TRANSIT = "IN_TRANSIT", "In transit"
    DAMAGED = "DAMAGED", "Damaged"
    QUARANTINED = "QUARANTINED", "Quarantined"
    LOST = "LOST", "Lost"
    EXPIRED = "EXPIRED", "Expired"
    RETURNED = "RETURNED", "Returned"
    DISPOSED = "DISPOSED", "Disposed"
    SCRAP_PENDING = "SCRAP_PENDING", "Scrap pending"


class InventoryStatus(BaseModel, OrgOwnedModel, SoftDeleteModel):
    code = models.CharField(max_length=30)
    name_en = models.CharField(max_length=100)
    name_bn = models.CharField(max_length=100, blank=True, default="")
    counts_as_stock = models.BooleanField(default=True)
    available_for_issue = models.BooleanField(default=False)
    is_system = models.BooleanField(default=False, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization", "code"], name="inventory_status_org_code_uniq"),
            # Stock that is not part of the organization's stock cannot be issued from.
            models.CheckConstraint(
                condition=Q(counts_as_stock=True) | Q(available_for_issue=False),
                name="inventory_status_issuable_counts",
            ),
        ]
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class ReasonDirection(models.TextChoices):
    INCREASE = "INCREASE", "Increases stock"
    DECREASE = "DECREASE", "Decreases stock"
    EITHER = "EITHER", "Either"


class AdjustmentReason(BaseModel, OrgOwnedModel, SoftDeleteModel):
    """The configurable list of reason codes an adjustment, a disposal or a write-off must carry (CONCEPT §50).
    A transaction stores the reason's code as text, so history stays readable if the reason is retired."""

    code = models.CharField(max_length=40)
    name_en = models.CharField(max_length=150)
    name_bn = models.CharField(max_length=150, blank=True, default="")
    direction = models.CharField(max_length=10, choices=ReasonDirection.choices, default=ReasonDirection.EITHER)
    is_system = models.BooleanField(default=False, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization", "code"], name="inventory_reason_org_code_uniq"),
        ]
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code
