# ruff: noqa: E501
"""br_store: the status line of a requisition (docs/WORKFLOW.md, "Requisition and limits"; 13.4). One row per step, in the
order it happens: sent, the SSAE decided, the AEN/SAEN decide (only when they are asked), ready, issued. Each says when,
who and why. The web page and the phone show the same rows."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from apps.br_org.models import Employee
from apps.workflow.models import ActionKind, ApprovalInstance, InstanceStatus, RequisitionState
from core.accounts.models import User
from core.audit.models import AuditLog

from . import rulebook
from .models import BrReqInfo, BrReqIssue

DONE, NOW, NEXT, PART, STOPPED = "done", "now", "next", "part", "stopped"
DECISIONS = {"approved": DONE, "passed_on": DONE, "sent_back": STOPPED, "rejected": STOPPED}
OPEN = (RequisitionState.APPROVED, RequisitionState.PARTIALLY_ISSUED)


def names(ids: set[uuid.UUID]) -> dict[uuid.UUID, dict[str, str]]:
    found = {
        user.pk: {"by_bn": user.display_name, "by_en": user.display_name} for user in User.objects.filter(pk__in=ids)
    }
    for person in Employee.objects.filter(user__in=ids):
        assert person.user_id is not None
        found[person.user_id] = {
            "by_bn": person.name_bn or person.name_en, "by_en": person.name_en or person.name_bn,
        }  # fmt: skip
    return found


def status_line(info: BrReqInfo, trail: list[AuditLog], issues: list[BrReqIssue]) -> list[dict[str, Any]]:
    """`trail`: BR's own audit rows of this requisition, oldest first. `issues`: the stock outs that stand."""
    r = info.requisition
    if r.submitted_at is None:
        return []
    rows = [(x.action.rsplit(".", 1)[-1], x) for x in trail]
    starts = [n for n, (action, _) in enumerate(rows) if action == "submitted"]
    if starts:  # sent back and sent again: only the last round counts
        rows = rows[starts[-1] :]
    out: list[dict[str, Any]] = []

    def add(key: str, state: str, at: datetime | None = None, by: Any = None, **more: Any) -> None:
        out.append({"key": key, "state": state, "at": at, "by": by, "result": "", "reason": "", **more})

    add("sent", DONE, r.submitted_at, r.requester_id)
    passed = False
    for action, row in rows:
        if action not in DECISIONS:
            continue
        said = (row.changes or {}).get("after", {})
        level = said.get("level") or ("above" if passed else "incharge")
        passed = passed or action == "passed_on"
        add(level, DECISIONS[action], row.at, row.actor_id, result=action, reason=said.get("comment", ""))
    if r.state == RequisitionState.PENDING_APPROVAL:
        waits = ApprovalInstance.objects.filter(
            organization_id=r.organization_id, document_type="requisition", document_id=r.pk,
            status=InstanceStatus.PENDING,
        ).first()  # fmt: skip
        first = waits is None or (
            waits.steps[waits.current_step].get("resolver") == rulebook.INCHARGE
            # handed up by the In-Charge: it is no longer theirs
            and not waits.actions.filter(action=ActionKind.DELEGATE, step=waits.current_step).exists()
        )
        add("incharge" if first else "above", NOW)
    if r.state in (RequisitionState.CANCELLED, RequisitionState.EXPIRED):
        ended = next((x for action, x in reversed(rows) if action == "cancelled"), None)
        add(r.state.lower(), STOPPED, ended.at if ended else r.updated_at, ended.actor_id if ended else None)
    elif r.state not in (RequisitionState.REJECTED, RequisitionState.DRAFT):
        is_open, complete = r.state in OPEN, r.state == RequisitionState.COMPLETED
        put = (
            next((x for action, x in reversed(rows) if action == "ready"), None) if complete or info.ready_at else None
        )
        ready = complete or bool(info.ready_at)
        add(
            "ready", DONE if ready else NOW if is_open else NEXT, put.at if put else None, put.actor_id if put else None
        )
        last = issues[-1] if issues else None
        state = DONE if complete else PART if last else NOW if info.ready_at else NEXT
        add(
            "issued", state, last.created_at if last else None,
            (last.confirmed_by_id or last.created_by_id) if last else None, challan_no=last.challan_no if last else "",
        )  # fmt: skip
    people = names({x["by"] for x in out if x["by"]})
    return [
        {**{k: v for k, v in x.items() if k != "by"}, **people.get(x["by"], {"by_bn": "", "by_en": ""})} for x in out
    ]
