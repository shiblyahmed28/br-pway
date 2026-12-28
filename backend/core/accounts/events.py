"""Events of the accounts app that can notify somebody (see core/notifications/registry.py)."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from core.notifications.registry import DefaultRule, EventContext, EventTypeDef, Text, register

from . import selectors


def _user_context(payload: Mapping[str, Any]) -> EventContext | None:
    user = selectors.user_by_id(uuid.UUID(str(payload["user_id"])))
    if user is None:
        return None
    return EventContext(
        data={"user_name": user.display_name or user.username, "username": user.username},
        subject_user_id=user.pk,
        org_unit_id=selectors.unit_id_of(user),
        link="/br/users",
    )


register(
    EventTypeDef(
        code="accounts.user.created",
        name_en="User created",
        name_bn="ব্যবহারকারী তৈরি",
        build=_user_context,
        permission="users.user.view",
        admin_bcc=True,
        variables=("user_name", "username", "organization_name", "recipient_name"),
        default_rule=DefaultRule(("EMAIL", "IN_APP"), {"roles": ["ORG_ADMIN"]}),
        templates={
            "en": Text(
                "New user: {{ user_name }}",
                "An account for {{ user_name }} ({{ username }}) was created in {{ organization_name }}.",
            ),
            "bn": Text(
                "নতুন ব্যবহারকারী: {{ user_name }}",
                "{{ organization_name }} প্রতিষ্ঠানে {{ user_name }} ({{ username }}) এর জন্য একটি অ্যাকাউন্ট তৈরি হয়েছে।",
            ),
        },
    ),
)
