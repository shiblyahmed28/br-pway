"""Photo and signature of an employee (D-BR-093). The files are core attachments of the employee record; only a
person who manages the users of that office may add or read them: a signature can be copied."""

from __future__ import annotations

import uuid
from typing import Any

from django.db import transaction

from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import ValidationFailed
from core.files import owners, sniff
from core.files import services as files
from core.files.selectors import LOGO_TYPES
from core.organizations.models import Organization

from .models import Employee
from .selectors import HRM_MANAGE

OWNER_TYPE = "br_org.employee"
KINDS = ("photo", "signature")
MAX_BYTES = 1024 * 1024  # it is printed on every challan the person signs


def _refuse(code: str, en: str, bn: str) -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": "file", "code": code, "message": en}])


@transaction.atomic
def set_picture(actor: User, organization: Organization, employee: Employee, kind: str, upload: Any) -> Employee:
    """Store a PNG, JPEG or WebP picture of at most 1 MB and make it the person's photo or signature."""
    if upload.size > MAX_BYTES:
        raise _refuse("too_large", "The picture is larger than 1 MB.", "ছবিটি ১ মেগাবাইটের চেয়ে বড়।")
    if sniff.content_type_of(upload.read(), str(upload.name or "")) not in LOGO_TYPES:
        raise _refuse("not_an_image", "Choose a PNG, JPEG or WebP picture.", "PNG, JPEG বা WebP ছবি দিন।")
    upload.seek(0)
    return _save(
        actor, organization, employee, kind, files.upload(actor, organization, OWNER_TYPE, employee.pk, upload)
    )


@transaction.atomic
def clear_picture(actor: User, organization: Organization, employee: Employee, kind: str) -> Employee:
    """Stop using the picture; the file stays in core's files (papers already printed used it)."""
    return _save(actor, organization, employee, kind, None)


def _save(actor: User, organization: Organization, employee: Employee, kind: str, picture: Any) -> Employee:
    before = getattr(employee, f"{kind}_id")
    setattr(employee, kind, picture)
    employee.save(update_fields=[kind, "updated_at"])
    after = picture.pk if picture else None
    changes = {kind: [str(before) if before else None, str(after) if after else None]}
    audit.record(actor, "br_org.employee.picture_set", employee, changes, organization=organization)
    return employee


def _owner(organization: Organization, pk: uuid.UUID) -> owners.OwnerRecord | None:
    found = Employee.objects.filter(organization=organization, pk=pk).select_related("office").first()
    return owners.OwnerRecord(found, found.office.org_unit_id) if found else None


def register() -> None:
    owners.register(OWNER_TYPE, _owner, view_permission=HRM_MANAGE)
