"""Approval chains and the approvals under way (9.1, DECISIONS B11).

A chain (`ApprovalWorkflow`) is design; an `ApprovalInstance` carries its own copy of the steps and approvers, so
editing a chain never changes an approval that is waiting.
FUTURE: parallel branches / BPMN."""

from __future__ import annotations

from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.db.models import Q

from core.common.models import BaseModel, OrgOwnedModel, SoftDeleteModel, VersionedModel


class StepMode(models.TextChoices):
    ANY_ONE = "ANY_ONE", "Any one approver"
    ALL_REQUIRED = "ALL_REQUIRED", "Every approver"
    MIN_N_OF_M = "MIN_N_OF_M", "At least N of the approvers"


class InstanceStatus(models.TextChoices):
    PENDING = "PENDING", "Waiting"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    RETURNED = "RETURNED", "Returned"
    CANCELLED = "CANCELLED", "Withdrawn"


class ActionKind(models.TextChoices):
    APPROVE = "APPROVE", "Approve"
    REJECT = "REJECT", "Reject"
    RETURN = "RETURN", "Return"
    DELEGATE = "DELEGATE", "Delegate"


class ApprovalWorkflow(BaseModel, OrgOwnedModel, SoftDeleteModel, VersionedModel):
    document_type = models.CharField(max_length=40)
    name_en = models.CharField(max_length=200)
    name_bn = models.CharField(max_length=200, blank=True, default="")
    priority = models.PositiveIntegerField(default=100)  # the lowest matching one wins
    conditions = models.JSONField(default=dict, blank=True)  # all must hold; empty: always

    class Meta:
        ordering = ["document_type", "priority", "id"]
        indexes = [models.Index(fields=["organization", "document_type", "priority"], name="wf_org_type_idx")]


class ApprovalStep(BaseModel, OrgOwnedModel):
    workflow = models.ForeignKey(ApprovalWorkflow, on_delete=models.CASCADE, related_name="steps")
    order = models.PositiveIntegerField()
    mode = models.CharField(max_length=20, choices=StepMode.choices, default=StepMode.ANY_ONE)
    min_approvals = models.PositiveIntegerField(default=1)  # used by MIN_N_OF_M
    org_unit_head = models.BooleanField(default=False)  # the head of the requester's organization unit
    permission_holders = models.BooleanField(default=False)  # whoever may approve this document in its warehouse

    class Meta:
        ordering = ["order"]
        constraints = [
            models.UniqueConstraint(fields=["workflow", "order"], name="wf_step_order_unique"),
            models.CheckConstraint(condition=Q(min_approvals__gte=1), name="wf_step_min_positive"),
        ]


class ApprovalStepRole(BaseModel, OrgOwnedModel):
    step = models.ForeignKey(ApprovalStep, on_delete=models.CASCADE, related_name="roles")
    role = models.ForeignKey("rbac.Role", on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["step", "role"], name="wf_step_role_unique")]


class ApprovalStepUser(BaseModel, OrgOwnedModel):
    step = models.ForeignKey(ApprovalStep, on_delete=models.CASCADE, related_name="users")
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["step", "user"], name="wf_step_user_unique")]


class ApprovalInstance(BaseModel, OrgOwnedModel, VersionedModel):
    document_type = models.CharField(max_length=40)
    document_id = models.UUIDField()
    document_number = models.CharField(max_length=60, blank=True, default="")
    document_version = models.PositiveIntegerField(default=1)  # an approval of an older draft counts for nothing
    warehouse = models.ForeignKey(
        "warehouses.Warehouse", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    requester = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    authors = ArrayField(models.UUIDField(), default=list, blank=True)  # nobody of these approves their own
    workflow = models.ForeignKey(ApprovalWorkflow, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    steps = models.JSONField(default=list, blank=True)  # [{order, mode, n, roles, users, head, holders, approvers}]
    current_step = models.PositiveIntegerField(default=0)  # index into `steps`
    waiting_on = ArrayField(models.UUIDField(), default=list, blank=True)  # who has yet to act on the current step
    status = models.CharField(max_length=10, choices=InstanceStatus.choices, default=InstanceStatus.PENDING)
    completed_at = models.DateTimeField(null=True, blank=True)
    reminded_at = models.DateTimeField(null=True, blank=True)  # or when the current step began

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "document_type", "document_id"],
                condition=Q(status="PENDING"),
                name="wf_one_pending_per_document",
            )
        ]
        indexes = [
            models.Index(fields=["organization", "status", "reminded_at"], name="wf_inst_status_idx"),
            models.Index(fields=["organization", "document_type", "document_id"], name="wf_inst_document_idx"),
            GinIndex(fields=["waiting_on"], name="wf_inst_waiting_idx"),
        ]


class ApprovalAction(BaseModel, OrgOwnedModel):
    instance = models.ForeignKey(ApprovalInstance, on_delete=models.CASCADE, related_name="actions")
    step = models.PositiveIntegerField()
    actor = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    action = models.CharField(max_length=10, choices=ActionKind.choices)
    comment = models.CharField(max_length=500, blank=True, default="")
    delegated_to = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["instance", "step", "actor"], condition=Q(action="APPROVE"), name="wf_one_approval_per_person"
            )
        ]
