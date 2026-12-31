"""Tells people about approvals in BR's words (D-BR-091, D-BR-127).

The next approver: the module that starts an approval tells the people of the first step itself. Every later step,
every delegation, and the first step of a paper that has no message of its own become one BR message here.

The writer: every answer (approved, sent back, rejected) reaches the person who sent the paper. Some papers have their
own words for an answer (`OWN_ANSWER`); all others use the three `br.paper.*` messages."""

from __future__ import annotations

import uuid
from typing import Any

from apps.br_comms.notify.services import emit
from apps.br_org.models import Office
from apps.br_reports.numwords import bn_digits
from apps.workflow.models import ActionKind, ApprovalInstance, InstanceStatus
from core.accounts.models import User
from core.common import events

CODE = "br.approval.next_step"
NO_FIRST_MESSAGE = {"br_pool_move", "br_reversal", "br_unused_return"}  # nothing else tells their first approver
ANSWERS = {
    InstanceStatus.APPROVED: "br.paper.approved",
    InstanceStatus.RETURNED: "br.paper.sent_back",
    InstanceStatus.REJECTED: "br.paper.rejected",
}
_ALL = frozenset(ANSWERS)
OWN_ANSWER: dict[str, frozenset[str]] = {  # the module sends a message of its own for these answers
    "requisition": _ALL,
    "br_stock_in_incharge": _ALL,
    "br_direct_out_tier": _ALL,
    "br_direct_out_incharge": frozenset({InstanceStatus.RETURNED, InstanceStatus.REJECTED}),
    "br_pr": frozenset({InstanceStatus.APPROVED}),
    "br_opening": frozenset({InstanceStatus.APPROVED}),  # br.opening.locked
    "br_transfer_dispatch": frozenset({InstanceStatus.APPROVED}),  # br.transfer.dispatched
}


def _ours(instance: ApprovalInstance) -> bool:
    return instance.document_type.startswith("br_") or instance.document_type == "requisition"


def _told_already(instance: ApprovalInstance, user_id: uuid.UUID) -> bool:
    """The first step of a BR document: `br.<module>.submitted` went to these people. A delegate was not among them."""
    if not _ours(instance) or instance.document_type in NO_FIRST_MESSAGE or instance.current_step > 0:
        return False
    if instance.document_type == "requisition" and instance.steps[0].get("resolver") != "office_in_charge":
        return False  # `br.req.created` goes to the store; written by its In-Charge, it waits for the AEN/SAEN
    return not instance.actions.filter(action=ActionKind.DELEGATE, delegated_to_id=user_id, step=0).exists()


def words(instance: ApprovalInstance) -> dict[str, str]:
    """What a message says about the paper, in both languages."""
    from .selectors_inbox import rows

    row = rows([instance], instance.organization)[0]
    return {
        "no": row["number"],
        "document_bn": row["type_name_bn"],
        "document_en": row["type_name_en"],
        # a damage report has no number before it is approved: no gap in the sentence then
        "paper_bn": f"{row['type_name_bn']} {bn_digits(row['number'])}".strip(),
        "paper_en": f"{row['type_name_en']} {row['number']}".strip(),
        "detail_bn": row["detail_bn"],
        "detail_en": row["detail_en"],
    }


def office_of(instance: ApprovalInstance) -> Office | None:
    if instance.warehouse_id is None:
        return None
    return Office.objects.filter(organization_id=instance.organization_id, warehouse_id=instance.warehouse_id).first()


def tell_approvers(code: str, instance: ApprovalInstance, user_ids: list[uuid.UUID], **more: Any) -> None:
    emit(
        code,
        office=office_of(instance),
        ref=("workflow.approval", str(instance.document_id)),
        context={"approver_user_ids": [str(x) for x in user_ids], **words(instance), **more},
    )


def on_requested(*, organization_id: Any, instance_id: Any, user_id: Any, **_: Any) -> None:
    instance = (
        ApprovalInstance.objects.filter(pk=instance_id, organization_id=organization_id, status=InstanceStatus.PENDING)
        .select_related("organization", "requester")
        .first()
    )
    if instance is None or _told_already(instance, user_id):
        return
    tell_approvers(CODE, instance, [user_id])


def on_answered(*, organization_id: Any, instance_id: Any, actor_id: Any, comment: str = "", **_: Any) -> None:
    instance = (
        ApprovalInstance.objects.filter(pk=instance_id, organization_id=organization_id)
        .select_related("organization", "requester")
        .first()
    )
    if instance is None or not _ours(instance) or instance.requester_id is None:
        return
    code = ANSWERS.get(InstanceStatus(instance.status))
    if code is None or instance.status in OWN_ANSWER.get(instance.document_type, ()):
        return
    emit(
        code,
        office=office_of(instance),
        actor=User.objects.filter(pk=actor_id).first() if actor_id else None,
        ref=("workflow.answer", str(instance.document_id)),
        context={
            "subject_user_id": str(instance.requester_id),
            "reason": comment,
            "link": _back_to(instance),
            **words(instance),
        },
    )


def _back_to(instance: ApprovalInstance) -> str:
    """Where the writer finds the paper again. Who asked on the phone opens the requisition; the store its page."""
    if instance.document_type == "br_unused_return":
        from .models import BrReturn

        row = BrReturn.objects.filter(pk=instance.document_id).select_related("requisition").first()
        if row is not None and row.requisition is not None and row.requisition.requester_id == instance.requester_id:
            return f"/br/requisitions?id={row.requisition_id}"
        return "/br/returns"
    return MINE.get(instance.document_type, "/br/approvals")


MINE = {  # where the writer finds the paper again
    "br_damage": "/br/returns?tab=damage",
    "br_pool_move": "/br/returns?tab=move",
    "br_reversal": "/br/returns?tab=reversal",
    "br_audit": "/br/audit",
    "br_opening": "/br/opening",
    "br_pr": "/br/pr",
    "br_return_reopen": "/br/monthly",
    "br_direct_out_incharge": "/br/out",
    "br_transfer_dispatch": "/br/transfer",
    "br_transfer_shortage": "/br/transfer",
}


def connect() -> None:
    events.subscribe("approval.requested", on_requested)
    events.subscribe("approval.answered", on_answered)
