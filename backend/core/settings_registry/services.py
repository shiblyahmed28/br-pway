"""Writes of the settings registry: setting values, module flags, terminology and number series. Every change is
audited in the same transaction. `next_number` is the only way a business number is taken."""

from __future__ import annotations

import re
import uuid
from datetime import date
from typing import Any

from django.core.exceptions import ImproperlyConfigured
from django.db import connection, transaction
from django.utils import timezone

from core.accounts.models import User
from core.audit import services as audit
from core.common.crypto import encrypt
from core.common.exceptions import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    ServiceUnavailable,
    ValidationFailed,
)
from core.organizations import selectors as org_selectors
from core.organizations import services as org_services
from core.organizations.models import FiscalYear, Organization
from core.rbac import selectors as rbac_selectors

from . import registry, selectors
from .models import FeatureFlag, NumberSeries, SettingValue, TerminologyOverride
from .registry import Level

MANAGE = "settings.config.manage"


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def _guard_organization_wide(actor: User, organization: Organization) -> None:
    """Configuration belongs to the whole organization, so holding the permission for one unit is not enough."""
    if not rbac_selectors.effective_scope(actor, organization, MANAGE).everything:
        raise PermissionDeniedError(
            "Changing settings needs an organization-wide role.",
            message_bn="সেটিংস পরিবর্তনের জন্য পুরো প্রতিষ্ঠানব্যাপী ভূমিকা প্রয়োজন।",
            code="scope_too_narrow",
        )


def _guard_level(actor: User, organization: Organization, level: str) -> None:
    if level == Level.SYSTEM:
        if not actor.is_super_admin:
            raise PermissionDeniedError(
                "Only a super admin changes system-wide settings.",
                message_bn="শুধু সুপার অ্যাডমিন পুরো সিস্টেমের সেটিংস পরিবর্তন করতে পারেন।",
            )
    elif level == Level.ORGANIZATION:
        _guard_organization_wide(actor, organization)
    else:
        # FUTURE(3.2, 4.2): item and warehouse overrides through the API, once the row can be checked against
        # the organization and the caller's warehouse scope.
        raise _invalid(
            "level", "This level cannot be set yet.", "এই স্তরে এখনও সেট করা যায় না।", "level_not_available"
        )


def _changed() -> None:
    selectors.bump_version()
    transaction.on_commit(selectors.bump_version)


# ---------------------------------------------------------------- setting values
@transaction.atomic
def set_value(
    actor: User | None,
    key: str,
    value: Any,
    *,
    organization: Organization | None = None,
    warehouse_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
) -> None:
    """Store `value` for `key` at the level the target arguments name (none: system). `value=None` removes the
    override, so the key resolves from the level above again. No permission check: see `change_setting`."""
    definition = registry.definition(key)
    if item_id is not None:
        level = Level.ITEM
    elif warehouse_id is not None:
        level = Level.WAREHOUSE
    elif organization is not None:
        level = Level.ORGANIZATION
    else:
        level = Level.SYSTEM
    if level not in definition.levels:
        raise _invalid("level", "This setting cannot be set at this level.", "এই স্তরে এই সেটিংটি সেট করা যায় না।")
    if level != Level.SYSTEM and organization is None:
        raise ValueError("a warehouse or item value needs its organization")

    guard = registry.guard_of(key)
    if guard is not None and organization is not None:
        now = selectors.get(key, org=organization)
        if (definition.default if value is None else value) != now:
            guard(organization.pk)

    target = {
        "key": key,
        "level": level.value,
        "organization_id": organization.pk if organization else None,
        "warehouse_id": warehouse_id,
        "item_id": item_id,
    }
    row = SettingValue.objects.select_for_update().filter(**target).defer("secret_value").first()

    def visible(raw: Any) -> Any:  # what the audit entry may show
        return audit_mask if definition.secret and raw is not None else raw

    audit_mask = "***"
    before = None
    if row is not None:
        before = audit_mask if definition.secret else row.value

    if value is None:
        if row is None:
            return
        audit.record(
            actor, "settings.value.cleared", row,
            {"key": key, "level": level.value, "before": before, "after": None},
        )  # fmt: skip
        SettingValue.objects.filter(pk=row.pk).delete()
        _changed()
        return

    try:
        value = definition.clean(value)
    except registry.InvalidValue as exc:
        raise _invalid("value", exc.en, exc.bn) from None
    if definition.secret:
        if not value:
            raise _invalid("value", "Enter the secret value.", "গোপন মানটি দিন।", "required")
        try:
            encrypt("probe")
        except ImproperlyConfigured:
            raise ServiceUnavailable(
                "Secrets cannot be stored: FIELD_ENCRYPTION_KEY is not configured on the server.",
                message_bn="গোপন মান সংরক্ষণ করা যাচ্ছে না: সার্ভারে FIELD_ENCRYPTION_KEY সেট করা নেই।",
            ) from None
        columns = {"value": None, "secret_value": value}
    else:
        columns = {"value": value, "secret_value": None}

    if row is None:
        row = SettingValue.objects.create(**target, **columns, created_by=actor, updated_by=actor)
    else:
        for name, column_value in columns.items():
            setattr(row, name, column_value)
        row.updated_by = actor
        row.save()
    audit.record(
        actor, "settings.value.changed", row,
        {"key": key, "level": level.value, "before": before, "after": visible(value)},
    )  # fmt: skip
    _changed()


def change_setting(actor: User, organization: Organization, key: str, level: str, value: Any) -> None:
    """`PUT /settings/{key}/`: who may set what, then `set_value`."""
    if not registry.is_registered(key):
        raise NotFoundError()
    _guard_level(actor, organization, level)
    set_value(actor, key, value, organization=organization if level == Level.ORGANIZATION else None)


# ---------------------------------------------------------------- module flags
@transaction.atomic
def change_module(actor: User, organization: Organization, key: str, level: str, enabled: bool | None) -> None:
    """Turn a module on or off at system or organization level; `enabled=None` removes the override."""
    if not registry.is_module(key):
        raise NotFoundError()
    _guard_level(actor, organization, level)
    owner = organization if level == Level.ORGANIZATION else None
    row = FeatureFlag.objects.select_for_update().filter(key=key, organization=owner).first()
    before = row.enabled if row else None
    if enabled is None:
        if row is None:
            return
        audit.record(actor, "settings.module.cleared", row, {"key": key, "before": before, "after": None})
        row.delete()
        return
    if row is None:
        row = FeatureFlag.objects.create(
            key=key, organization=owner, enabled=enabled, created_by=actor, updated_by=actor
        )
    else:
        row.enabled = enabled
        row.updated_by = actor
        row.save()
    audit.record(actor, "settings.module.changed", row, {"key": key, "before": before, "after": enabled})


# ---------------------------------------------------------------- terminology
TERM_FIELDS = ("key", "text_en", "text_bn", "is_active")
TERM_KEY_RE = re.compile(r"^[A-Za-z0-9_.:-]+$")


def _check_texts(term: TerminologyOverride) -> None:
    if not term.text_en.strip() and not term.text_bn.strip():
        raise _invalid("text_en", "Enter the English or the Bangla text.", "ইংরেজি অথবা বাংলা লেখাটি দিন।", "required")


@transaction.atomic
def create_term(actor: User, organization: Organization, data: dict[str, Any]) -> TerminologyOverride:
    _guard_organization_wide(actor, organization)
    key = data["key"]
    if not TERM_KEY_RE.match(key):
        raise _invalid(
            "key",
            "The key may contain letters, digits, '.', ':', '_' and '-'.",
            "কী-তে শুধু অক্ষর, সংখ্যা, '.', ':', '_' ও '-' থাকতে পারে।",
        )
    term = TerminologyOverride.objects.for_org(organization).select_for_update().filter(key=key).first()
    if term is not None and term.is_active:
        raise ConflictError("This label is already overridden.", message_bn="এই লেবেলটি ইতিমধ্যে পরিবর্তন করা আছে।")
    before: dict[str, Any] = {}
    if term is None:
        term = TerminologyOverride(organization=organization, key=key, created_by=actor)
    else:  # it was removed earlier: bring the row back
        before = audit.snapshot(term, TERM_FIELDS)
        term.is_active, term.deactivated_at, term.deactivated_by = True, None, None
    term.text_en = data.get("text_en", "").strip()
    term.text_bn = data.get("text_bn", "").strip()
    term.updated_by = actor
    _check_texts(term)
    term.save()
    changes = audit.diff(before, audit.snapshot(term, TERM_FIELDS))
    audit.record(actor, "settings.terminology.created", term, changes)
    return term


@transaction.atomic
def update_term(actor: User, term: TerminologyOverride, data: dict[str, Any]) -> TerminologyOverride:
    _guard_organization_wide(actor, term.organization)
    before = audit.snapshot(term, TERM_FIELDS)
    for name in ("text_en", "text_bn"):
        if name in data:
            setattr(term, name, data[name].strip())
    _check_texts(term)
    term.updated_by = actor
    term.save()
    audit.record(actor, "settings.terminology.updated", term, audit.diff(before, audit.snapshot(term, TERM_FIELDS)))
    return term


@transaction.atomic
def remove_term(actor: User, term: TerminologyOverride) -> None:
    _guard_organization_wide(actor, term.organization)
    term.updated_by = actor
    term.deactivate(actor)
    audit.record(actor, "settings.terminology.deactivated", term, audit.diff({"is_active": True}, {"is_active": False}))


# ---------------------------------------------------------------- number series
DEFAULT_PATTERN = "{PREFIX}-{YYYY}-{SEQ:6}"
SERIES_FIELDS = ("doc_type", "fiscal_year", "prefix", "pattern")

DOC_TYPE_RE = re.compile(r"^[a-z][a-z0-9_.]{0,59}$")
PREFIX_RE = re.compile(r"^[A-Z0-9][A-Z0-9/_-]{0,19}$")
_TOKEN_RE = re.compile(r"\{(PREFIX|FY|YYYY|SEQ:([1-9]|1[0-2]))\}")
_LITERAL_RE = re.compile(r"^[A-Za-z0-9/_.-]*$")


def check_pattern(pattern: str) -> None:
    tokens = [match.group(1) for match in _TOKEN_RE.finditer(pattern)]
    if not _LITERAL_RE.match(_TOKEN_RE.sub("", pattern)):
        raise _invalid(
            "pattern",
            "Use only {PREFIX}, {FY}, {YYYY}, {SEQ:n} (n = 1-12), letters, digits, '/', '_', '.' and '-'.",
            "শুধু {PREFIX}, {FY}, {YYYY}, {SEQ:n} (n = ১-১২), অক্ষর, সংখ্যা, '/', '_', '.' ও '-' ব্যবহার করুন।",
        )
    if sum(token.startswith("SEQ:") for token in tokens) != 1:
        raise _invalid("pattern", "The pattern needs exactly one {SEQ:n}.", "প্যাটার্নে ঠিক একটি {SEQ:n} থাকতে হবে।")
    if "FY" not in tokens and "YYYY" not in tokens:
        raise _invalid(
            "pattern",
            "The pattern needs {FY} or {YYYY}: the counter restarts every fiscal year.",
            "প্যাটার্নে {FY} অথবা {YYYY} থাকতে হবে: প্রতি অর্থবছরে গণনা নতুন করে শুরু হয়।",
        )


def render(pattern: str, prefix: str, fiscal_year: FiscalYear, sequence: int) -> str:
    def value(match: re.Match[str]) -> str:
        name = match.group(1)
        if name == "PREFIX":
            return prefix
        if name == "FY":
            return str(fiscal_year.code)
        if name == "YYYY":  # the year the fiscal year starts in: a calendar year would repeat across the reset
            return str(fiscal_year.start_date.year)
        return str(sequence).zfill(int(match.group(2)))

    return _TOKEN_RE.sub(value, pattern)


def _fiscal_year(organization: Organization, day: date) -> FiscalYear:
    year = org_selectors.fiscal_years(organization).filter(start_date__lte=day, end_date__gte=day).first()
    return year or org_services.get_or_create_fiscal_year(None, organization, day)


def next_number(
    organization: Organization,
    doc_type: str,
    day: date,
    *,
    default_prefix: str | None = None,
    prefix: str | None = None,
) -> str:
    """Take the next number of `doc_type` for the fiscal year containing `day`.

    Must run inside the transaction that stores the document: the series row stays locked until that transaction ends,
    so a rollback gives the number back and numbers have no gaps. A new fiscal year starts at 1, with the prefix and
    pattern of the previous year (or `default_prefix` for a type never numbered before). `prefix` replaces the series'
    prefix in this number (a prefix that is a setting of its own, like the OID's).
    """
    if not connection.in_atomic_block:
        raise RuntimeError("next_number() must be called inside transaction.atomic() of the document that uses it")
    if not DOC_TYPE_RE.match(doc_type):
        raise ValueError(f"Invalid document type {doc_type!r}")
    fiscal_year = _fiscal_year(organization, day)
    existing = NumberSeries.objects.for_org(organization).filter(doc_type=doc_type)
    series = existing.filter(fiscal_year=fiscal_year).select_for_update().first()
    if series is None:
        previous = existing.order_by("-fiscal_year__start_date").first()
        defaults = {
            "prefix": previous.prefix if previous else (default_prefix or doc_type.split(".")[-1].upper()[:20]),
            "pattern": previous.pattern if previous else DEFAULT_PATTERN,
        }
        # A concurrent first allocation blocks on the unique constraint and then finds the winner's row.
        created, _ = NumberSeries.objects.get_or_create(
            organization=organization, doc_type=doc_type, fiscal_year=fiscal_year, defaults=defaults
        )
        series = NumberSeries.objects.select_for_update().get(pk=created.pk)
    sequence = series.next_value
    series.next_value = sequence + 1
    series.save(update_fields=["next_value"])
    return render(series.pattern, prefix or series.prefix, fiscal_year, sequence)


def _check_prefix(prefix: str) -> None:
    if not PREFIX_RE.match(prefix):
        raise _invalid(
            "prefix",
            "The prefix is 1-20 characters: capital letters, digits, '/', '_' or '-'.",
            "প্রিফিক্স ১-২০ অক্ষর: বড় হাতের অক্ষর, সংখ্যা, '/', '_' বা '-'।",
        )


@transaction.atomic
def create_series(actor: User, organization: Organization, data: dict[str, Any]) -> NumberSeries:
    """Configure a document type's numbering for the current fiscal year. FUTURE(13.3): numbering administration."""
    _guard_organization_wide(actor, organization)
    if not DOC_TYPE_RE.match(data["doc_type"]):
        raise _invalid(
            "doc_type",
            "Use lower-case letters, digits, '.' and '_'.",
            "ছোট হাতের অক্ষর, সংখ্যা, '.' ও '_' ব্যবহার করুন।",
        )
    pattern = data.get("pattern") or DEFAULT_PATTERN
    _check_prefix(data["prefix"])
    check_pattern(pattern)
    fiscal_year = _fiscal_year(organization, timezone.localdate())
    if NumberSeries.objects.for_org(organization).filter(doc_type=data["doc_type"], fiscal_year=fiscal_year).exists():
        raise ConflictError(
            "This document type already has a series for the current fiscal year.",
            message_bn="এই ধরনের নথির জন্য চলতি অর্থবছরে সিরিজ আগে থেকেই আছে।",
        )
    series = NumberSeries.objects.create(
        organization=organization,
        doc_type=data["doc_type"],
        fiscal_year=fiscal_year,
        prefix=data["prefix"],
        pattern=pattern,
        created_by=actor,
        updated_by=actor,
    )
    changes = audit.diff({}, audit.snapshot(series, SERIES_FIELDS))
    audit.record(actor, "settings.number_series.created", series, changes)
    return series


@transaction.atomic
def update_series(actor: User, series: NumberSeries, data: dict[str, Any]) -> NumberSeries:
    """Change prefix or pattern. The counter is never set by hand."""
    _guard_organization_wide(actor, series.organization)
    series = NumberSeries.objects.select_for_update().select_related("fiscal_year").get(pk=series.pk)
    before = audit.snapshot(series, SERIES_FIELDS)
    if "prefix" in data:
        _check_prefix(data["prefix"])
        series.prefix = data["prefix"]
    if "pattern" in data:
        check_pattern(data["pattern"])
        series.pattern = data["pattern"]
    series.updated_by = actor
    series.save()
    changes = audit.diff(before, audit.snapshot(series, SERIES_FIELDS))
    audit.record(actor, "settings.number_series.updated", series, changes)
    return series
