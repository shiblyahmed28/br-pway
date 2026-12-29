# ruff: noqa: E501
"""br_purchase: the steps of a purchase requisition and how long each one took (docs/WORKFLOW.md, "Other store work";
docs/KPI.md, "purchase requisitions by step and age"; 13.8). Every date is a stored one: the approval engine keeps when a
paper was sent and when each person answered, the requisition keeps when it was closed."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from datetime import datetime
from decimal import Decimal
from typing import Any

from django.utils import timezone

from apps.br_org.models import Office
from apps.br_store.selectors_status import DONE, NEXT, NOW, PART, STOPPED, _names
from apps.workflow.models import ActionKind, ApprovalInstance, InstanceStatus
from core.organizations.models import Organization

from .models import OPEN_FOR_SUPPLY, PrStatus, PurchaseRequisition
from .services import TYPE, value_of

SUPPLY = "supply"
AGES = ((30, "to_30"), (90, "to_90"))  # days; what waits longer is "over_90"
ZERO = Decimal(0)


def _days(start: datetime, end: datetime | None) -> int:
    """Calendar days in Dhaka."""
    return (timezone.localdate(end or timezone.now()) - timezone.localdate(start)).days


def _rounds(organization: Organization, ids: Collection[uuid.UUID]) -> dict[uuid.UUID, ApprovalInstance]:
    """The last round of approval of each: one that was sent back and sent again starts anew."""
    found = (
        ApprovalInstance.objects.filter(organization=organization, document_type=TYPE, document_id__in=ids)
        .prefetch_related("actions")
        .order_by("created_at", "id")
    )
    return {x.document_id: x for x in found}


def _steps(pr: PurchaseRequisition, asked: ApprovalInstance | None) -> list[dict[str, Any]]:
    """`{key, state, since, at, by, reason, days}` per step, in the order it happens. `since`: when it began to wait."""
    if asked is None:
        return []
    answers = {
        x.step: x
        for x in sorted(asked.actions.all(), key=lambda a: a.created_at)
        if x.action in (ActionKind.APPROVE, ActionKind.REJECT, ActionKind.RETURN)
    }
    out: list[dict[str, Any]] = []

    def add(
        key: str, state: str, since: datetime | None, at: datetime | None = None, by: Any = None, **more: Any
    ) -> None:
        out.append({
            "key": key, "state": state, "since": since, "at": at, "by": by, "reason": "",
            "days": _days(since, at) if since else None, **more,
        })  # fmt: skip

    add("sent", DONE, asked.created_at, asked.created_at, asked.requester_id)
    since: datetime | None = asked.created_at
    pending = asked.status == InstanceStatus.PENDING
    for n, step in enumerate(asked.steps):
        key, answer = step.get("resolver") or "sub_division", answers.get(n)
        if answer is not None and answer.action != ActionKind.APPROVE:
            add(key, STOPPED, since, answer.created_at, answer.actor_id, reason=answer.comment)
            return out
        if answer is None:
            if not pending:  # taken back, or answered in a way that ended it
                return out
            add(key, NOW if n == asked.current_step else NEXT, since if n == asked.current_step else None)
            since = None
            continue
        add(key, DONE, since, answer.created_at, answer.actor_id, reason=answer.comment)
        since = answer.created_at
    if pr.status in OPEN_FOR_SUPPLY:
        add(SUPPLY, PART if pr.status == PrStatus.PARTLY_RECEIVED else NOW, since)
    elif pr.status == PrStatus.CLOSED or (pr.status == PrStatus.CANCELLED and pr.closed_reason):
        stopped = bool(pr.closed_reason)
        add(
            SUPPLY,
            STOPPED if stopped else DONE,
            since,
            pr.closed_at,
            pr.updated_by_id if stopped else None,
            reason=pr.closed_reason,
        )
    elif pending:
        add(SUPPLY, NEXT, None)
    return out


def steps_of(organization: Organization, pr: PurchaseRequisition) -> list[dict[str, Any]]:
    """The steps of one requisition with the names of who answered."""
    found = _steps(pr, _rounds(organization, [pr.pk]).get(pr.pk))
    names = _names({x["by"] for x in found if x["by"]})
    return [
        {**{k: v for k, v in x.items() if k != "by"}, **names.get(x["by"], {"by_bn": "", "by_en": ""})} for x in found
    ]


def waiting(organization: Organization, prs: Collection[PurchaseRequisition]) -> dict[uuid.UUID, dict[str, Any]]:
    """Where each open requisition waits now: `{step, since, days}`. One that waits for nobody is left out."""
    rounds = _rounds(organization, [x.pk for x in prs])
    out = {}
    for pr in prs:
        if pr.status != PrStatus.IN_APPROVAL and pr.status not in OPEN_FOR_SUPPLY:
            continue
        now = next((x for x in _steps(pr, rounds.get(pr.pk)) if x["state"] in (NOW, PART)), None)
        if now is not None:
            out[pr.pk] = {"step": now["key"], "since": now["since"], "days": now["days"]}
    return out


def _empty(step: str) -> dict[str, Any]:
    return {"step": step, "to_30": 0, "to_90": 0, "over_90": 0, "value": ZERO, "no_rate": 0}


def ages(organization: Organization, offices: Collection[Office]) -> list[dict[str, Any]]:
    """Purchase requisitions by step and age: how many wait up to 30, 31 to 90 and over 90 days, and their value. Those
    without a value are counted in `no_rate`, not guessed."""
    prs = list(
        PurchaseRequisition.objects.filter(
            organization=organization, office__in=offices, status__in=(PrStatus.IN_APPROVAL, *OPEN_FOR_SUPPLY)
        ).prefetch_related("lines")
    )
    now = waiting(organization, prs)
    table: dict[str, dict[str, Any]] = {key: _empty(key) for key in ("sub_division", "division", "zone", SUPPLY)}
    for pr in prs:
        if (at := now.get(pr.pk)) is None:
            continue
        row = table.setdefault(at["step"], _empty(at["step"]))
        row[next((name for limit, name in AGES if at["days"] <= limit), "over_90")] += 1
        worth = value_of(pr.lines.all())
        if worth is None:
            row["no_rate"] += 1
        else:
            row["value"] += worth
    return list(table.values())
