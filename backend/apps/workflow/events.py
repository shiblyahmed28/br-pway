"""What the approval engine tells people (9.1). Both are private to the person they are about."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from core.notifications.registry import DefaultRule, EventContext, EventTypeDef, Text, register

from . import registry
from .models import ApprovalInstance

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
