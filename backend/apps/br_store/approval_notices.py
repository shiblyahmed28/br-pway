"""Tells the next approver (D-BR-091). The module that starts an approval tells the people of the first step in its own
words. Core's engine then moves the document from step to step and only core announced that: in core's words, half in
English, and never to a person whose login has no real address. Here every later step, every delegation and every
approval of a core document becomes one BR message."""

from __future__ import annotations

import uuid
from typing import Any

from apps.br_comms.notify.services import emit
from apps.br_org.models import Office
from apps.workflow.models import ActionKind, ApprovalInstance, InstanceStatus
from core.common import events

CODE = "br.approval.next_step"


def _told_already(instance: ApprovalInstance, user_id: uuid.UUID) -> bool:
    """The first step of a BR document: `br.<module>.submitted` went to these people. A delegate was not among them."""
    ours = instance.document_type.startswith("br_") or instance.document_type == "requisition"
    if not ours or instance.current_step > 0:
        return False
    return not instance.actions.filter(action=ActionKind.DELEGATE, delegated_to_id=user_id, step=0).exists()


def on_requested(*, organization_id: Any, instance_id: Any, user_id: Any, **_: Any) -> None:
    from .selectors_inbox import rows

    instance = (
        ApprovalInstance.objects.filter(pk=instance_id, organization_id=organization_id, status=InstanceStatus.PENDING)
        .select_related("organization", "requester")
        .first()
    )
    if instance is None or _told_already(instance, user_id):
        return
    row = rows([instance], instance.organization)[0]
    emit(
        CODE,
        office=(
            Office.objects.filter(organization_id=organization_id, warehouse_id=instance.warehouse_id).first()
            if instance.warehouse_id
            else None
        ),
        ref=("workflow.approval", str(instance.document_id)),
        context={
            "approver_user_ids": [str(user_id)],
            "no": row["number"],
            "document_bn": row["type_name_bn"],
            "document_en": row["type_name_en"],
            "detail_bn": row["detail_bn"],
            "detail_en": row["detail_en"],
        },
    )


def connect() -> None:
    events.subscribe("approval.requested", on_requested)
