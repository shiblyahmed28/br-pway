# ruff: noqa: E501
"""br_store: store settings writes (4.1). Every change is audited with the old and the new values (core audit log).
The checks of who may change what live in the views (`br.settings.manage` plus scope); the rules live here."""

from __future__ import annotations

import uuid
from decimal import Decimal, InvalidOperation
from typing import Any, cast

from django.db import transaction

from apps.br_org.models import Office
from apps.inventory.models import StockPool
from apps.masterdata.models import Item
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import NotFoundError, ValidationFailed
from core.organizations.models import Organization
from core.settings_registry import services as settings_services

from . import policy
from .models import IssueLimit, OfficeEnforcement, WorkType

RESOLVERS = ("office_in_charge", "sub_division", "division", "zone")
SUBDIV_MODES = ("aen", "saen", "either")
MAX_QTY = Decimal(10) ** 11  # DECIMAL(14,3)
MAX_VALUE = Decimal(10) ** 12  # DECIMAL(14,2)


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


# ---------------------------------------------------------------- enforcement: system defaults
@transaction.atomic
def save_defaults(actor: User, organization: Organization, data: dict[str, Any]) -> None:
    """The system-wide switches: `incharge` {txn: bool}, `inspection_transfer` bool, `inspection_min_value` int (0: every
    transfer). Each key that changes writes its own audit entry (core's settings service)."""
    for txn, on in (data.get("incharge") or {}).items():
        if txn not in policy.TXN_TYPES:
            raise _invalid("incharge", f"Unknown transaction type {txn}.", f"অজানা লেনদেনের ধরন {txn}।", "unknown_txn")
        settings_services.set_value(actor, f"br.enforce.incharge_{txn}", bool(on), organization=organization)
    if "inspection_transfer" in data:
        settings_services.set_value(
            actor, "br.enforce.inspection_transfer", bool(data["inspection_transfer"]), organization=organization
        )
    if "inspection_min_value" in data:
        settings_services.set_value(
            actor, "br.inspection.min_value", int(data["inspection_min_value"]), organization=organization
        )


# ---------------------------------------------------------------- enforcement: one office's override
@transaction.atomic
def save_override(
    actor: User, organization: Organization, office: Office, txn_type: str, *,
    incharge: bool | None, inspection: bool | None, reason: str = "",
) -> OfficeEnforcement | None:  # fmt: skip
    """An office's own answer for one transaction type (`incharge`) or for transfer inspection (`inspection`, row
    `transfer_receive`). Both None removes the override: the office follows the default again."""
    is_inspection = txn_type == policy.INSPECTION_TXN
    if not is_inspection and txn_type not in policy.TXN_TYPES:
        raise _invalid("txn_type", "Unknown transaction type.", "অজানা লেনদেনের ধরন।", "unknown_txn")
    if is_inspection and incharge is not None:
        raise _invalid("incharge", "Only inspection is set for transfer receipt.", "গ্রহণে শুধু পরিদর্শন ঠিক করা যায়।")
    if not is_inspection and inspection is not None:
        raise _invalid("inspection", "Inspection is set for transfer receipt only.", "পরিদর্শন শুধু স্থানান্তর গ্রহণে।")
    row = OfficeEnforcement.objects.select_for_update().filter(office=office, txn_type=txn_type).first()
    before = {
        "incharge": None if row is None else row.incharge_required,
        "inspection": None if row is None else row.inspection_required,
        "reason": "" if row is None else row.reason,
    }
    if incharge is None and inspection is None:
        if row is not None:
            row.delete()
            audit.record(
                actor,
                "br_store.override.removed",
                office,
                audit.diff({**before, "txn": txn_type}, {}),
                organization=organization,
            )
        return None
    if row is None:
        row = OfficeEnforcement(organization=organization, office=office, txn_type=txn_type, created_by=actor)
    row.incharge_required, row.inspection_required, row.reason, row.updated_by = (
        incharge,
        inspection,
        reason.strip(),
        actor,
    )
    row.save()
    after = {"incharge": incharge, "inspection": inspection, "reason": row.reason}
    audit.record(
        actor,
        "br_store.override.saved",
        office,
        audit.diff({**before, "txn": txn_type}, {**after, "txn": txn_type}),
        organization=organization,
    )
    return row


# ---------------------------------------------------------------- issue limits
def _number(field: str, raw: Any, high: Decimal, places: str) -> Decimal | None:
    if raw is None or str(raw).strip() == "":
        return None
    try:
        value = Decimal(str(raw).strip())
    except InvalidOperation:
        raise _invalid(field, "Enter a number.", "সংখ্যা লিখুন।") from None
    if not value.is_finite() or value < 0 or value >= high:
        raise _invalid(field, "The number is out of range.", "সংখ্যাটি সীমার বাইরে।", "out_of_range")
    return value.quantize(Decimal(places))


def _tiers(raw: Any) -> list[dict[str, Any]]:
    tiers: list[dict[str, Any]] = []
    for entry in raw or []:
        try:
            factor = Decimal(str(entry["over_factor"]))
            resolver = str(entry["resolver"])
        except (KeyError, InvalidOperation, TypeError):
            raise _invalid(
                "tiers", "A tier needs over_factor and resolver.", "ধাপে over_factor ও resolver দিন।"
            ) from None
        if factor < 1 or factor >= 1000:
            raise _invalid("tiers", "A tier factor is at least 1.", "ধাপের গুণক কমপক্ষে ১।", "bad_factor")
        if resolver not in RESOLVERS:
            raise _invalid("tiers", "A tier names an unknown approver.", "ধাপে অজানা অনুমোদনকারী।", "unknown_resolver")
        tiers.append({"over_factor": str(factor.normalize()), "resolver": resolver})
    factors = [Decimal(t["over_factor"]) for t in tiers]
    if factors != sorted(factors):
        raise _invalid(
            "tiers", "Tiers go from the smallest factor up.", "ধাপগুলো ছোট গুণক থেকে বড়র দিকে।", "tier_order"
        )
    return tiers


def _limit_state(row: IssueLimit | None) -> dict[str, Any]:
    if row is None:
        return {}
    return {
        "item": str(row.item_id or ""), "pool": str(row.pool_id or ""),
        "per_issue_qty": str(row.per_issue_qty or ""), "per_issue_value": str(row.per_issue_value or ""),
        "per_month_qty": str(row.per_month_qty or ""), "per_month_value": str(row.per_month_value or ""),
        "tiers": row.tiers, "active": row.is_active,
    }  # fmt: skip


@transaction.atomic
def save_limit(
    actor: User, organization: Organization, office: Office, data: dict[str, Any], limit_id: uuid.UUID | None = None
) -> IssueLimit:
    """Add a limit (`item` or `pool`, exactly one) or change one. At least one of the four measures is needed."""
    if office.warehouse_id is None:
        raise NotFoundError()
    row = None
    if limit_id is not None:
        row = (
            IssueLimit.objects.select_for_update().filter(organization=organization, office=office, pk=limit_id).first()
        )
        if row is None:
            raise NotFoundError()
    item_id, pool_id = (data.get("item"), data.get("pool")) if row is None else (row.item_id, row.pool_id)
    if bool(item_id) == bool(pool_id):
        raise _invalid(
            "item", "Choose an item or a category, not both.", "আইটেম বা ক্যাটাগরি দিন, দুটো নয়।", "item_xor_pool"
        )
    if row is None:
        if item_id and not Item.objects.filter(organization=organization, pk=item_id).exists():
            raise NotFoundError()
        if pool_id and not StockPool.objects.for_org(organization).filter(pk=pool_id, is_active=True).exists():
            raise NotFoundError()
        clash = IssueLimit.objects.filter(
            office=office, is_active=True, item_id=cast(Any, item_id), pool_id=cast(Any, pool_id)
        )
        if clash.exists():
            raise _invalid(
                "item", "This office already has a limit for it.", "এই অফিসের জন্য সীমা আগেই আছে।", "limit_exists"
            )
    before = _limit_state(row)
    if row is None:
        row = IssueLimit(organization=organization, office=office, item_id=item_id, pool_id=pool_id, created_by=actor)
    for field, high, places in (
        ("per_issue_qty", MAX_QTY, "0.001"), ("per_issue_value", MAX_VALUE, "0.01"),
        ("per_month_qty", MAX_QTY, "0.001"), ("per_month_value", MAX_VALUE, "0.01"),
    ):  # fmt: skip
        if field in data:
            setattr(row, field, _number(field, data[field], high, places))
    if "tiers" in data:
        row.tiers = _tiers(data["tiers"])
    if all(getattr(row, f) is None for f in ("per_issue_qty", "per_issue_value", "per_month_qty", "per_month_value")):
        raise _invalid("per_issue_qty", "Give at least one limit.", "কমপক্ষে একটি সীমা দিন।", "no_measure")
    row.is_active, row.updated_by = True, actor
    row.save()
    audit.record(actor, "br_store.limit.saved", row, audit.diff(before, _limit_state(row)), organization=organization)
    return row


@transaction.atomic
def remove_limit(actor: User, organization: Organization, office: Office, limit_id: uuid.UUID) -> None:
    """Switch a limit off (it is kept for the history)."""
    row = (
        IssueLimit.objects.select_for_update()
        .filter(organization=organization, office=office, pk=limit_id, is_active=True)
        .first()
    )
    if row is None:
        raise NotFoundError()
    before = _limit_state(row)
    row.is_active, row.updated_by = False, actor
    row.save()
    audit.record(actor, "br_store.limit.removed", row, audit.diff(before, _limit_state(row)), organization=organization)


@transaction.atomic
def copy_limits(
    actor: User, organization: Organization, source: Office, targets: list[Office], *, replace: bool = False
) -> dict[str, int]:
    """Copy the active limits of one store to other stores. A target that already has a limit for the same item or pool
    keeps it unless `replace`."""
    made = changed = skipped = 0
    for target in targets:
        if target.pk == source.pk or target.warehouse_id is None:
            continue
        for row in IssueLimit.objects.filter(organization=organization, office=source, is_active=True):
            mine = IssueLimit.objects.filter(
                office=target, is_active=True, item_id=cast(Any, row.item_id), pool_id=cast(Any, row.pool_id)
            ).first()
            if mine is not None and not replace:
                skipped += 1
                continue
            numbers = {
                f: getattr(row, f) for f in ("per_issue_qty", "per_issue_value", "per_month_qty", "per_month_value")
            }
            payload = {**numbers, "tiers": row.tiers}
            if mine is None:
                save_limit(actor, organization, target, {"item": row.item_id, "pool": row.pool_id, **payload})
                made += 1
            else:
                save_limit(actor, organization, target, payload, limit_id=mine.pk)
                changed += 1
    return {"created": made, "replaced": changed, "skipped": skipped}


# ---------------------------------------------------------------- approval chains
@transaction.atomic
def save_chain(actor: User, organization: Organization, doc_type: str, chain: list[str]) -> list[str]:
    """Set the chain of a document type (`br.chain.<type>`). The In-Charge step is not edited here: the In-Charge switch
    puts it first or takes it out when a document is submitted (`policy.chain_for`)."""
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
    settings_services.set_value(actor, policy.CHAINS[doc_type][0], ",".join(cleaned), organization=organization)
    return cleaned


@transaction.atomic
def save_subdivision_approver(actor: User, organization: Organization, mode: str) -> str:
    """Who approves at an AEN/SAEN office: `aen`, `saen` or `either` (any one of the two)."""
    if mode not in SUBDIV_MODES:
        raise _invalid("mode", "Choose AEN, SAEN or either.", "এইএন, এসএইএন বা যেকোনো একজন বেছে নিন।", "bad_mode")
    settings_services.set_value(actor, "br.approver.subdiv", mode, organization=organization)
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
