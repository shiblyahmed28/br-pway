"""Unsent forms kept on the server (D-BR-059). Only the owner reads or writes a draft."""

from __future__ import annotations

import json
import re
from typing import Any

from core.accounts.models import User
from core.common.exceptions import ValidationFailed
from core.organizations.models import Organization

from .models import BrFormDraft

KEY = re.compile(r"^[A-Za-z0-9:/_.-]{1,80}$")
MAX_BYTES = 64 * 1024


def _key(key: str) -> str:
    if not KEY.match(key):
        raise ValidationFailed("The draft name is not valid.", message_bn="খসড়ার নাম সঠিক নয়।")
    return key


def get(user: User, organization: Organization, key: str) -> dict[str, Any] | None:
    row = BrFormDraft.objects.filter(organization=organization, user=user, key=_key(key)).first()
    return None if row is None else {"data": row.data, "saved_at": row.updated_at}


def put(user: User, organization: Organization, key: str, data: Any) -> dict[str, Any]:
    if not isinstance(data, dict) or len(json.dumps(data)) > MAX_BYTES:
        raise ValidationFailed("The draft is too large.", message_bn="খসড়া খুব বড়।")
    row, _ = BrFormDraft.objects.update_or_create(
        organization=organization, user=user, key=_key(key),
        defaults={"data": data, "created_by": user, "updated_by": user},
    )  # fmt: skip
    return {"data": row.data, "saved_at": row.updated_at}


def delete(user: User, organization: Organization, key: str) -> None:
    BrFormDraft.objects.filter(organization=organization, user=user, key=_key(key)).delete()
