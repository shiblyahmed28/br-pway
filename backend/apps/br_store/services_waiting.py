"""br_store: papers that wait too long (docs/WORKFLOW.md, "No answer"; D-BR-127).

Run from Celery beat every hour. After `br.approval.reminder_days` the approvers of the open step are reminded, and
again after as many days. After `br.approval.den_after_days` the DEN may answer a step of the AEN/SAEN too, and is
told on that day. Both numbers are those the paper was sent with. A second run at the same time changes and sends
nothing: the approval remembers its last reminder, and the DEN is let in once."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.br_org import services as org_services
from apps.br_org.models import Office
from apps.workflow import registry as workflow_registry
from apps.workflow.models import ApprovalInstance, InstanceStatus
from apps.workflow.services import engine
from core.settings_registry import selectors as settings_selectors

from . import approval_notices, rulebook

REMINDER, DEN_MAY_ACT = "br.approval.reminder", "br.approval.den_may_act"


def ours(instance: ApprovalInstance) -> bool:
    """A paper of a BR store: this job reminds about it, not the job of the base."""
    if instance.document_type not in rulebook.BY_TYPE or instance.warehouse_id is None:
        return False
    return Office.objects.filter(
        organization_id=instance.organization_id, warehouse_id=instance.warehouse_id
    ).exists()  # fmt: skip


def _days(instance: ApprovalInstance, key: str) -> timedelta:
    raw = instance.rules.get(key)
    return timedelta(days=int(raw if raw is not None else settings_selectors.get(key, org=instance.organization)))


def _den_is_due(instance: ApprovalInstance, now: datetime) -> bool:
    step = instance.steps[instance.current_step]
    paper = rulebook.BY_TYPE[instance.document_type]
    if not paper.den_after or step.get("resolver") != rulebook.SUBDIV or rulebook.DIVISION in step.get("also", ()):
        return False
    return now >= engine.waiting_since(instance) + _days(instance, rulebook.DEN_RULE)


def _reminder_is_due(instance: ApprovalInstance, now: datetime) -> bool:
    last = instance.reminded_at or engine.waiting_since(instance)
    return now >= last + _days(instance, rulebook.REMINDER_RULE)


def _one(pk: Any, now: datetime) -> tuple[int, int]:
    with transaction.atomic():
        seen = ApprovalInstance.objects.select_related("organization").get(pk=pk)
        kind = workflow_registry.get(seen.document_type)
        if kind is None:
            return 0, 0
        kind.load(seen.organization, seen.document_id)  # the document first, then the approval, as an answer does
        instance = (
            ApprovalInstance.objects.select_for_update(of=("self",))
            .select_related("organization", "requester")
            .get(pk=pk)
        )
        if instance.status != InstanceStatus.PENDING or not instance.steps:
            return 0, 0
        late, let_in = _reminder_is_due(instance, now), []
        if _den_is_due(instance, now):
            let_in = engine.widen(instance.organization, instance.pk, rulebook.DIVISION)
            instance.refresh_from_db()
            if let_in:
                approval_notices.tell_approvers(DEN_MAY_ACT, instance, let_in)
        told = [x for x in instance.waiting_on if x not in let_in] if late else []
        if late:
            instance.reminded_at = now
            instance.save(update_fields=["reminded_at", "updated_at"])
        if told:
            approval_notices.tell_approvers(REMINDER, instance, told)
        return int(bool(told)), int(bool(let_in))


def remind_and_escalate(now: datetime | None = None) -> dict[str, int]:
    """`{reminded, den}`: how many papers were reminded about, and how many the DEN may now answer."""
    now = now or timezone.now()
    organization = org_services.br_organization()
    rows = ApprovalInstance.objects.for_org(organization).filter(
        status=InstanceStatus.PENDING, document_type__in=list(rulebook.BY_TYPE)
    )
    reminded = den = 0
    for instance in rows.select_related("organization").order_by("created_at"):
        if not instance.steps or not ours(instance):
            continue
        if _reminder_is_due(instance, now) or _den_is_due(instance, now):
            one, other = _one(instance.pk, now)
            reminded, den = reminded + one, den + other
    return {"reminded": reminded, "den": den}


def register() -> None:
    workflow_registry.take_reminders(ours)
