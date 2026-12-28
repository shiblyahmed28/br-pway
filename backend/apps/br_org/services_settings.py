"""Changing a master setting. Only the Admin role holds `br.settings.manage` for the whole organization; a narrower
grant of it (a DEN of the first build had one) changes nothing any more."""

from __future__ import annotations

from typing import Any

from django.db import transaction

from core.accounts.models import User
from core.common.exceptions import NotFoundError, PermissionDeniedError, ValidationFailed
from core.organizations.models import Organization
from core.settings_registry import registry
from core.settings_registry import services as settings_services
from core.settings_registry.registry import Level

from . import selectors
from .models import Office

MANAGE = "br.settings.manage"


def ensure_admin(actor: User, organization: Organization) -> None:
    if not selectors.user_scope(actor, organization, MANAGE).everything:
        raise PermissionDeniedError(
            "This change needs an organization-wide role.",
            message_bn="এই পরিবর্তনের জন্য পুরো প্রতিষ্ঠানব্যাপী ভূমিকা প্রয়োজন।",
            code="scope_too_narrow",
        )


def store_of(organization: Organization, key: str) -> Office:
    office = Office.objects.filter(organization=organization, key=key, warehouse__isnull=False).first()
    if office is None:
        raise NotFoundError()
    return office


@transaction.atomic
def change(
    actor: User, organization: Organization, key: str, value: Any, *, reason: str, office: Office | None = None
) -> None:
    """Set one master setting, in general or for one store. `value=None`: back to the general value or the default."""
    ensure_admin(actor, organization)
    if key not in {k for row in registry.master_rows() for k in row.keys}:
        raise NotFoundError()
    why = settings_services.need_reason(reason)
    if office is not None and Level.WAREHOUSE not in registry.definition(key).levels:
        en = "This setting is the same for every store."
        raise ValidationFailed(
            en, message_bn="এই সেটিং সব স্টোরের জন্য একই।",
            details=[{"field": "office", "code": "not_per_store", "message": en}],
        )  # fmt: skip
    warehouse_id = office.warehouse_id if office is not None else None
    settings_services.set_value(actor, key, value, organization=organization, warehouse_id=warehouse_id, reason=why)
