"""br_store: store settings writes (4.1). Every change is audited with the old and the new values (core audit log).
The checks of who may change what live in the views (only the Admin, `ensure_admin`); the rules live here."""

from __future__ import annotations

import uuid
from typing import Any

from django.db import transaction

from apps.br_org.models import Office
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import NotFoundError, ValidationFailed
from core.organizations.models import Organization
from core.settings_registry import services as settings_services

from . import policy
from .models import WorkType

RESOLVERS = ("office_in_charge", "sub_division", "division", "zone")
SUBDIV_MODES = ("aen", "saen", "either")
INSPECTION = "br.enforce.inspection_transfer"


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


# ---------------------------------------------------------------- enforcement: the general rules
@transaction.atomic
def save_defaults(actor: User, organization: Organization, data: dict[str, Any], *, reason: str = "") -> None:
    """The general switches: `incharge` {txn: bool}, `inspection_transfer` bool, `inspection_min_value` int (0: every
    transfer). Each key that changes writes its own history row and audit entry (core's settings service)."""
    for txn, on in (data.get("incharge") or {}).items():
        if txn not in policy.TXN_TYPES:
            raise _invalid("incharge", f"Unknown transaction type {txn}.", f"অজানা লেনদেনের ধরন {txn}।", "unknown_txn")
        _set(actor, organization, f"br.enforce.incharge_{txn}", bool(on), reason)
    if "inspection_transfer" in data:
        _set(actor, organization, INSPECTION, bool(data["inspection_transfer"]), reason)
    if "inspection_min_value" in data:
        _set(actor, organization, "br.inspection.min_value", int(data["inspection_min_value"]), reason)


def _set(
    actor: User, organization: Organization, key: str, value: Any, reason: str, office: Office | None = None
) -> None:
    warehouse_id = office.warehouse_id if office is not None else None
    settings_services.set_value(actor, key, value, organization=organization, warehouse_id=warehouse_id, reason=reason)


# ---------------------------------------------------------------- enforcement: one store's own answer
@transaction.atomic
def save_override(
    actor: User, organization: Organization, office: Office, txn_type: str, *,
    incharge: bool | None, inspection: bool | None, reason: str = "",
) -> None:  # fmt: skip
    """A store's own answer for one transaction type (`incharge`) or for transfer inspection (`inspection`, type
    `transfer_receive`): the value of the same setting for this store. None: the store follows the general rule."""
    is_inspection = txn_type == policy.INSPECTION_TXN
    if not is_inspection and txn_type not in policy.TXN_TYPES:
        raise _invalid("txn_type", "Unknown transaction type.", "অজানা লেনদেনের ধরন।", "unknown_txn")
    if is_inspection and incharge is not None:
        raise _invalid("incharge", "Only inspection is set for transfer receipt.", "গ্রহণে শুধু পরিদর্শন ঠিক করা যায়।")
    if not is_inspection and inspection is not None:
        raise _invalid("inspection", "Inspection is set for transfer receipt only.", "পরিদর্শন শুধু স্থানান্তর গ্রহণে।")
    if office.warehouse_id is None:
        raise NotFoundError()
    key = INSPECTION if is_inspection else f"br.enforce.incharge_{txn_type}"
    _set(actor, organization, key, inspection if is_inspection else incharge, reason.strip(), office)


# ---------------------------------------------------------------- approval chains
@transaction.atomic
def save_chain(
    actor: User, organization: Organization, doc_type: str, chain: list[str], *, reason: str = ""
) -> list[str]:
    """Set the chain of a document type (`br.chain.<type>`). The In-Charge step is not edited here: the In-Charge switch
    puts it first or takes it out when a document is submitted (`rulebook.steps`)."""
    if doc_type not in policy.CHAINS:
        raise NotFoundError()
    cleaned = [c.strip() for c in chain if c.strip()]
    if any(c not in RESOLVERS for c in cleaned):
        raise _invalid("chain", "A step names an unknown approver.", "একটি ধাপে অজানা অনুমোদনকারী।", "unknown_resolver")
    if len(set(cleaned)) != len(cleaned):
        raise _invalid("chain", "A step appears twice.", "একটি ধাপ দুইবার আছে।", "duplicate_step")
    if not cleaned and doc_type != "over_limit":
        raise _invalid(
            "chain", "A chain needs at least one step.", "অনুমোদনের ধারায় কমপক্ষে একটি ধাপ চাই।", "empty_chain"
        )
    _set(actor, organization, policy.CHAINS[doc_type][0], ",".join(cleaned), reason)
    return cleaned


@transaction.atomic
def save_subdivision_approver(actor: User, organization: Organization, mode: str, *, reason: str = "") -> str:
    """Who approves at an AEN/SAEN office: `aen`, `saen` or `either` (any one of the two)."""
    if mode not in SUBDIV_MODES:
        raise _invalid("mode", "Choose AEN, SAEN or either.", "এইএন, এসএইএন বা যেকোনো একজন বেছে নিন।", "bad_mode")
    _set(actor, organization, "br.approver.subdiv", mode, reason)
    return mode


# ---------------------------------------------------------------- work types
@transaction.atomic
def save_work_type(
    actor: User, organization: Organization, data: dict[str, Any], work_type_id: uuid.UUID | None = None
) -> WorkType:
    """Add a work type or change one (names, order, on/off). Never deleted."""
    row = None
    if work_type_id is not None:
        row = WorkType.objects.select_for_update().filter(organization=organization, pk=work_type_id).first()
        if row is None:
            raise NotFoundError()
    before = (
        {}
        if row is None
        else {"name_bn": row.name_bn, "name_en": row.name_en, "sort": row.sort, "active": row.is_active}
    )
    if row is None:
        code = str(data.get("code", "")).strip().upper()
        if not code or len(code) > 30 or not code.replace("_", "").isalnum():
            raise _invalid(
                "code",
                "A code is letters, digits and _ (up to 30).",
                "কোডে অক্ষর, সংখ্যা ও _ (সর্বোচ্চ ৩০)।",
                "bad_code",
            )
        if WorkType.objects.filter(organization=organization, code=code).exists():
            raise _invalid("code", "This code is already used.", "এই কোড আগেই আছে।", "code_exists")
        row = WorkType(organization=organization, code=code, created_by=actor, sort=int(data.get("sort") or 0))
    if "name_bn" in data:
        row.name_bn = str(data["name_bn"]).strip()
    if "name_en" in data:
        row.name_en = str(data["name_en"]).strip()
    if "sort" in data:
        row.sort = int(data["sort"])
    if "is_active" in data:
        row.is_active = bool(data["is_active"])
    if not row.name_bn:
        raise _invalid("name_bn", "The Bangla name is required.", "বাংলা নাম আবশ্যক।", "required")
    row.updated_by = actor
    row.save()
    after = {"name_bn": row.name_bn, "name_en": row.name_en, "sort": row.sort, "active": row.is_active}
    audit.record(actor, "br_store.work_type.saved", row, audit.diff(before, after), organization=organization)
    return row
