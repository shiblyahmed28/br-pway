"""What the approval engine tells people (9.1). Both are private to the person they are about."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from core.notifications.registry import DefaultRule, EventContext, EventTypeDef, Text, register

from . import registry
from .models import ApprovalInstance, Requisition

VARIABLES = ("number", "document_type", "status", "comment", "organization_name", "recipient_name")


def _context(payload: Mapping[str, Any]) -> EventContext | None:
    instance = ApprovalInstance.objects.filter(
        pk=uuid.UUID(str(payload["instance_id"])), organization_id=uuid.UUID(str(payload["organization_id"]))
    ).first()
    if instance is None:
        return None
    kind = registry.get(instance.document_type)
    return EventContext(
        data={
            "number": instance.document_number,
            "document_type": kind.name_en if kind else instance.document_type,
            "status": instance.get_status_display(),
            "comment": str(payload.get("comment", "")),
        },
        subject_user_id=uuid.UUID(str(payload["user_id"])),
        warehouse_id=instance.warehouse_id,
        link=kind.link(instance.document_id) if kind else "",
    )


def _type(code: str, names: tuple[str, str], en: Text, bn: Text) -> EventTypeDef:
    return EventTypeDef(
        code=code,
        name_en=names[0],
        name_bn=names[1],
        build=_context,
        variables=VARIABLES,
        default_rule=DefaultRule(("IN_APP", "EMAIL"), {"event_user": True}),
        subject_only=True,
        templates={"en": en, "bn": bn},
    )


register(
    _type(
        "approval.requested",
        ("Approval requested", "অনুমোদন চাওয়া হয়েছে"),
        Text("Approval needed: {{ number }}", "{{ document_type }} {{ number }} is waiting for your approval."),
        Text("অনুমোদন প্রয়োজন: {{ number }}", "{{ document_type }} {{ number }} আপনার অনুমোদনের অপেক্ষায় আছে।"),
    ),
    _type(
        "approval.completed",
        ("Approval finished", "অনুমোদন সম্পন্ন"),
        Text("{{ status }}: {{ number }}", "{{ document_type }} {{ number }}: {{ status }}. {{ comment }}"),
        Text("{{ status }}: {{ number }}", "{{ document_type }} {{ number }}: {{ status }}। {{ comment }}"),
    ),
)


# ---------------------------------------------------------------- requisitions (9.3)
def _requisition(payload: Mapping[str, Any]) -> EventContext | None:
    requisition = (
        Requisition.objects.filter(
            pk=uuid.UUID(str(payload["requisition_id"])), organization_id=uuid.UUID(str(payload["organization_id"]))
        )
        .select_related("warehouse", "requester")
        .first()
    )
    if requisition is None:
        return None
    return EventContext(
        data={
            "number": requisition.number,
            "warehouse": requisition.warehouse.code,
            "requester": requisition.requester.display_name,
            "comment": str(payload.get("comment", "")),
        },
        subject_user_id=requisition.requester_id,
        warehouse_id=requisition.warehouse_id,
        link=f"/requisitions/{requisition.pk}",
    )


def _requisition_type(code: str, names: tuple[str, str], rule: DefaultRule, en: Text, bn: Text) -> EventTypeDef:
    return EventTypeDef(
        code=code,
        name_en=names[0],
        name_bn=names[1],
        build=_requisition,
        variables=("number", "warehouse", "requester", "comment", "organization_name", "recipient_name"),
        default_rule=rule,
        templates={"en": en, "bn": bn},
    )


register(
    _requisition_type(
        "requisition.submitted",
        ("Requisition submitted", "রিকুইজিশন জমা"),
        DefaultRule(("IN_APP",), {"warehouse_roles": ["STORE_INCHARGE"]}),
        Text("Requisition {{ number }}", "{{ requester }} submitted requisition {{ number }} to {{ warehouse }}."),
        Text("রিকুইজিশন {{ number }}", "{{ requester }} {{ warehouse }}-এ রিকুইজিশন {{ number }} জমা দিয়েছেন।"),
    ),
    _requisition_type(
        "requisition.approved",
        ("Requisition approved", "রিকুইজিশন অনুমোদিত"),
        DefaultRule(("IN_APP", "EMAIL"), {"event_user": True, "warehouse_roles": ["STORE_KEEPER"]}),
        Text("Approved: {{ number }}", "Requisition {{ number }} from {{ warehouse }} is approved. {{ comment }}"),
        Text("অনুমোদিত: {{ number }}", "{{ warehouse }}-এর রিকুইজিশন {{ number }} অনুমোদিত হয়েছে। {{ comment }}"),
    ),
    _requisition_type(
        "requisition.rejected",
        ("Requisition rejected", "রিকুইজিশন প্রত্যাখ্যাত"),
        DefaultRule(("IN_APP", "EMAIL"), {"event_user": True}),
        Text("Rejected: {{ number }}", "Requisition {{ number }} was rejected. {{ comment }}"),
        Text("প্রত্যাখ্যাত: {{ number }}", "রিকুইজিশন {{ number }} প্রত্যাখ্যাত হয়েছে। {{ comment }}"),
    ),
)
