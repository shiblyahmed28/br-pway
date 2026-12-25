# ruff: noqa: E501
"""The clean-up of the pilot item list: build a batch from the raw rows, let the administrator review the groups, and
create the items only when the batch is approved. Items, categories and units are made through core's services; the BR
profile and the allowed pools through br_items.services."""

from __future__ import annotations

import csv
import io
import uuid
from collections import OrderedDict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook

from apps.inventory.models import ItemPool, StockPool
from apps.inventory.services import pools as pool_services
from apps.masterdata import services as md
from apps.masterdata.models import UOM, Category, Item, ItemType
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import ConflictError, NotFoundError, ValidationFailed
from core.organizations.models import Organization

from . import services
from .cleanup import normalize
from .models import BatchStatus, CleanupBatch, CleanupGroup, CleanupRow, Decision

POOL_ORDER = [code for code, *_ in services.POOLS]
ITEM_TYPE_CODE = "PW-STORES"
RECOVERED_POOL = "SAR"
EDITABLE = (
    "name_bn", "name_en", "group_code", "pool_codes", "unit_code", "gauge", "rail_section", "decision", "merge_item",
)  # fmt: skip


@dataclass(frozen=True)
class RawRow:
    line_no: int
    name: str
    category: str
    condition: str


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def parse_tsv(text: str) -> list[RawRow]:
    """`slno, Item, categories, subcategories` separated by tabs; the first line is the header."""
    reader = csv.reader(io.StringIO(text), delimiter="\t")
    rows: list[RawRow] = []
    for number, cells in enumerate(reader):
        if number == 0 or not any(c.strip() for c in cells):
            continue
        if len(cells) < 4:
            raise _invalid(
                "file", f"Line {number + 1} has fewer than 4 columns.", f"{number + 1} নং লাইনে ৪টির কম কলাম।"
            )
        # a row with no numeric serial number gets one far above any real one, so it never collides with a real row
        slno = int(cells[0]) if cells[0].strip().isdigit() else 1_000_000 + number
        rows.append(RawRow(slno, cells[1], cells[2], cells[3]))
    return rows


def _sort_pools(codes: Iterable[str]) -> list[str]:
    return sorted(set(codes), key=lambda c: POOL_ORDER.index(c) if c in POOL_ORDER else 99)


@transaction.atomic
def build_batch(actor: User, organization: Organization, rows: Sequence[RawRow], source_name: str) -> CleanupBatch:
    """Group the rows by their normal name. Same name, one suggested item, pools = the union of its rows' pools. A name
    that is already an item in the organization is suggested as MERGE into it."""
    batch = CleanupBatch.objects.create(
        organization=organization, source_name=source_name[:200], raw_rows=len(rows), created_by=actor, updated_by=actor
    )
    grouped: OrderedDict[str, list[tuple[RawRow, normalize.NormalName]]] = OrderedDict()
    for row in rows:
        named = normalize.normalize_name(row.name)
        grouped.setdefault(named.name, []).append((row, named))
    existing = {i.name_bn: i for i in Item.objects.filter(organization=organization).exclude(name_bn="")}
    for key, members in grouped.items():
        reasons: set[str] = set()
        pools: list[str] = []
        records: list[dict[str, Any]] = []
        for row, named in members:
            pool = normalize.map_pool(row.category) or ""
            grade, flagged = normalize.map_grade(row.condition)
            reason = ""
            if named.condition and flagged:
                grade, flagged = named.condition, False  # the name says it where the column does not
            elif named.condition and named.condition != grade:
                flagged, reason = True, "condition_mismatch"
            if not pool:
                flagged, reason = True, "unknown_pool"
            elif flagged:
                reason = "null_condition"
            if reason:
                reasons.add(reason)
            if pool:
                pools.append(pool)
            records.append(
                {"line_no": row.line_no, "raw_name": row.name, "raw_category": row.category,
                 "raw_condition": row.condition, "pool_code": pool, "grade_code": grade, "flagged": flagged,
                 "flag_reason": reason}
            )  # fmt: skip
        group_code, _, _ = normalize.guess_group(key)
        match = existing.get(key)
        group = CleanupGroup.objects.create(
            organization=organization, batch=batch, key=key, name_bn=key, name_en="", group_code=group_code,
            pool_codes=_sort_pools(pools), unit_code=normalize.guess_unit(key), gauge=normalize.extract_gauge(key),
            rail_section=normalize.extract_rail_section(key), flagged=bool(reasons), flag_reasons=sorted(reasons),
            decision=Decision.MERGE if match else Decision.NEW, merge_item=match, created_by=actor, updated_by=actor,
        )  # fmt: skip
        CleanupRow.objects.bulk_create(
            CleanupRow(organization=organization, batch=batch, group=group, created_by=actor, updated_by=actor, **rec)
            for rec in records
        )
    batch.report = report(batch)
    batch.save(update_fields=["report", "updated_at"])
    audit.record(actor, "br_items.cleanup.created", batch, {"after": batch.report}, organization=organization)
    return batch


def report(batch: CleanupBatch) -> dict[str, int]:
    """What the review page and the command show: raw rows, groups, the items that would be created, flagged rows."""
    groups = batch.groups.all()
    return {
        "raw_rows": batch.raw_rows,
        "groups": groups.count(),
        "new_items": groups.filter(decision=Decision.NEW).count(),
        "merged": groups.filter(decision=Decision.MERGE).count(),
        "skipped": groups.filter(decision=Decision.SKIP).count(),
        "flagged_rows": batch.rows.filter(flagged=True).count(),
        "flagged_groups": groups.filter(flagged=True).count(),
    }


def _batch(organization: Organization, batch_id: uuid.UUID) -> CleanupBatch:
    batch = CleanupBatch.objects.filter(organization=organization, pk=batch_id).first()
    if batch is None:
        raise NotFoundError()
    return batch


def _draft(batch: CleanupBatch) -> None:
    if batch.status != BatchStatus.DRAFT:
        raise ConflictError(
            "This batch was already approved.", message_bn="এই ব্যাচটি আগেই অনুমোদিত হয়েছে।", code="batch_closed"
        )


@transaction.atomic
def update_group(
    actor: User, organization: Organization, batch_id: uuid.UUID, group_id: uuid.UUID, data: dict[str, Any]
) -> CleanupGroup:
    batch = CleanupBatch.objects.select_for_update().filter(organization=organization, pk=batch_id).first()
    if batch is None:
        raise NotFoundError()
    _draft(batch)
    group = CleanupGroup.objects.select_for_update().filter(batch=batch, pk=group_id).first()
    if group is None:
        raise NotFoundError()
    before = {name: str(getattr(group, name, "")) for name in EDITABLE}
    if "pool_codes" in data:
        wanted = _sort_pools(str(c).upper() for c in data["pool_codes"])
        known = set(StockPool.objects.for_org(organization).filter(is_active=True).values_list("code", flat=True))
        if not set(wanted) <= known:
            raise _invalid("pool_codes", "A category code is unknown.", "একটি ক্যাটাগরি কোড অজানা।", "unknown_pool")
        group.pool_codes = wanted
    if "group_code" in data:
        if data["group_code"] not in {g[0] for g in normalize.GROUPS_BY_CODE}:
            raise _invalid("group_code", "The item group is unknown.", "আইটেম গ্রুপ অজানা।", "unknown_group")
        group.group_code = data["group_code"]
    if "unit_code" in data:
        if not UOM.objects.for_org(organization).filter(code=data["unit_code"], is_active=True).exists():
            raise _invalid("unit_code", "The unit is unknown.", "একক অজানা।", "unknown_unit")
        group.unit_code = data["unit_code"]
    if "merge_item" in data:
        item = (
            Item.objects.filter(organization=organization, pk=data["merge_item"]).first()
            if data["merge_item"]
            else None
        )
        if data["merge_item"] and item is None:
            raise NotFoundError()
        group.merge_item = item
    for name in ("name_bn", "name_en", "gauge", "rail_section", "decision"):
        if name in data:
            setattr(group, name, data[name])
    if not group.name_bn.strip():
        raise _invalid("name_bn", "The name is required.", "নাম আবশ্যক।", "required")
    if group.decision == Decision.MERGE and group.merge_item_id is None:
        raise _invalid("merge_item", "Choose the item to merge into.", "যে আইটেমে মেলাবেন তা বেছে নিন।", "required")
    if group.decision != Decision.MERGE:
        group.merge_item = None
    elif group.merge_item is not None and group.merge_item.base_uom.code != group.unit_code:
        raise _invalid(  # D-BR-074: any item may be picked, but not one counted in another unit
            "merge_item", "That item is counted in another unit.", "ঐ আইটেম অন্য এককে গণনা হয়।", "unit_mismatch"
        )
    group.decided_by, group.updated_by = actor, actor
    group.save()
    after = {name: str(getattr(group, name, "")) for name in EDITABLE}
    audit.record(actor, "br_items.cleanup.group_decided", batch, audit.diff(before, after), organization=organization)
    batch.report = report(batch)
    batch.save(update_fields=["report", "updated_at"])
    return group


def _category(actor: User, organization: Organization, code: str) -> Category:
    full = f"PW-{code}"
    found = Category.objects.filter(organization=organization, code=full).first()
    if found:
        return found
    _, name_bn, name_en = next((g for g in normalize.GROUPS_BY_CODE if g[0] == code), (code, code, code))
    return md.create_category(
        actor, organization, {"code": full, "name_en": name_en, "name_bn": name_bn, "sku_prefix": full}
    )


def _item_type(actor: User, organization: Organization) -> ItemType:
    found = ItemType.objects.filter(organization=organization, code=ITEM_TYPE_CODE).first()
    if found:
        return found
    return md.create_item_type(
        actor, organization, {"code": ITEM_TYPE_CODE, "name_en": "P-Way stores", "name_bn": "পি-ওয়ে স্টোর সামগ্রী"}
    )


def _pool_ids(organization: Organization, codes: list[str]) -> list[uuid.UUID]:
    return list(StockPool.objects.for_org(organization).filter(code__in=codes).values_list("pk", flat=True))


def _with_recovered(codes: list[str]) -> list[str]:
    """The categories an imported item was found in, and S A Return: old material comes back there after the work
    (D-BR-100). None at all stays none: every category. On the item screen the administrator's own choice stands."""
    return [*codes, RECOVERED_POOL] if codes and RECOVERED_POOL not in codes else list(codes)


@transaction.atomic
def allow_recovered(actor: User, organization: Organization, items: Iterable[Item]) -> int:
    """Imported items from before D-BR-100: add S A Return to their categories. Returns how many were changed."""
    changed = 0
    for item in items:
        held = ItemPool.objects.for_org(organization).filter(item=item)
        codes = list(held.values_list("pool__code", flat=True))
        if (wanted := _with_recovered(codes)) != codes:
            pool_services.set_item_pools(actor, organization, item.pk, _pool_ids(organization, wanted))
            changed += 1
    return changed


def _make_item(actor: User, organization: Organization, spec: dict[str, Any]) -> Item:
    """Create one item and its BR profile and allowed pools."""
    uom = UOM.objects.for_org(organization).get(code=spec["unit_code"])
    item = md.create_item(
        actor, organization,
        {"name_en": spec["name_en"] or spec["name_bn"], "name_bn": spec["name_bn"],
         "category": _category(actor, organization, spec["group_code"]).pk, "item_type": _item_type(actor, organization).pk,
         "base_uom": uom.pk, "purchase_uom": uom.pk, "issue_uom": uom.pk},
    )  # fmt: skip
    pool_ids = _pool_ids(organization, spec["pool_codes"])
    services.save_profile(
        actor, organization, item.pk,
        {"gauge": spec["gauge"], "rail_section": spec["rail_section"], "legacy_names": spec["legacy_names"]},
        pool_ids,
    )  # fmt: skip
    return item


def _merge(actor: User, organization: Organization, item: Item, spec: dict[str, Any]) -> None:
    """Add the group's pools to an existing item (when it already lists pools) and its spellings to the legacy names."""
    current = list(ItemPool.objects.for_org(organization).filter(item=item).values_list("pool_id", flat=True))
    wanted = _pool_ids(organization, spec["pool_codes"])
    pools = list(dict.fromkeys([*current, *wanted])) if current else None  # no list: every pool, nothing to add
    profile = getattr(item, "br_profile", None)
    names = list(dict.fromkeys([*(profile.legacy_names if profile else []), *spec["legacy_names"]]))
    data: dict[str, Any] = {"legacy_names": names}
    if profile is None:
        data.update(gauge=spec["gauge"], rail_section=spec["rail_section"])
    services.save_profile(actor, organization, item.pk, data, pools)


def _spec(group: CleanupGroup) -> dict[str, Any]:
    raws = list(dict.fromkeys(group.rows.order_by("line_no").values_list("raw_name", flat=True)))
    return {
        "name_bn": group.name_bn, "name_en": group.name_en, "group_code": group.group_code,
        "pool_codes": _with_recovered(list(group.pool_codes)), "unit_code": group.unit_code, "gauge": group.gauge,
        "rail_section": group.rail_section, "legacy_names": [r for r in raws if not normalize.same_text(r, group.name_bn)],
    }  # fmt: skip


@transaction.atomic
def approve_batch(actor: User, organization: Organization, batch_id: uuid.UUID) -> CleanupBatch:
    """Create the items of every NEW group, merge the MERGE groups, leave out the SKIP groups. All or nothing. A NEW
    group with no pool must get one (or be left out) first: an item with no pool list could be held in every pool."""
    batch = CleanupBatch.objects.select_for_update().filter(organization=organization, pk=batch_id).first()
    if batch is None:
        raise NotFoundError()
    _draft(batch)
    groups = list(batch.groups.select_for_update().order_by("key"))
    open_ones = [g.key for g in groups if g.decision == Decision.NEW and not g.pool_codes]
    if open_ones:
        raise _invalid(
            "groups", f"{len(open_ones)} new items have no category: choose one or leave them out.",
            f"{len(open_ones)}টি নতুন আইটেমের ক্যাটাগরি নেই: ক্যাটাগরি বেছে নিন বা বাদ দিন।", "no_pool",
        )  # fmt: skip
    created = merged = pools_set = 0
    for group in groups:
        if group.decision == Decision.SKIP:
            continue
        spec = _spec(group)
        if group.decision == Decision.NEW:
            group.item = _make_item(actor, organization, spec)
            created += 1
            pools_set += len(spec["pool_codes"])
        else:
            assert group.merge_item is not None
            _merge(actor, organization, group.merge_item, spec)
            group.item = group.merge_item
            merged += 1
        group.save(update_fields=["item", "updated_at"])
    batch.status, batch.approved_by, batch.approved_at = BatchStatus.APPROVED, actor, timezone.now()
    batch.report = {**report(batch), "items_created": created, "items_merged": merged, "pools_set": pools_set}
    batch.updated_by = actor
    batch.save()
    audit.record(actor, "br_items.cleanup.approved", batch, {"after": batch.report}, organization=organization)
    return batch


# ---------------------------------------------------------------- the mapping sheet and the fixture
def export_mapping(batch: CleanupBatch) -> bytes:
    """The mapping for the person who checks it: every source line, what it became and what was decided."""
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.title = "mapping"
    sheet.append(
        ["line", "raw name", "category", "condition", "clean name", "pool", "grade", "decision", "item code", "flag"]
    )
    rows = batch.rows.select_related("group", "group__item").order_by("line_no")
    for r in rows:
        sheet.append(
            [r.line_no, r.raw_name, r.raw_category, r.raw_condition, r.group.name_bn, r.pool_code, r.grade_code,
             r.group.decision, r.group.item.code if r.group.item else "", r.flag_reason]
        )  # fmt: skip
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def fixture_from_rows(rows: Sequence[RawRow], source_name: str) -> dict[str, Any]:
    """The clean item list straight from the rules, without a database: what `export_clean_items` writes. It is the
    suggestion; an approved batch (`fixture_from_batch`) replaces it once BR has checked the mapping."""
    items: OrderedDict[str, dict[str, Any]] = OrderedDict()
    for row in rows:
        key = normalize.normalize_name(row.name).name
        pool = normalize.map_pool(row.category)
        item = items.setdefault(
            key,
            {"name_bn": key, "name_en": "", "group_code": normalize.guess_group(key)[0], "pool_codes": [],
             "unit_code": normalize.guess_unit(key), "gauge": normalize.extract_gauge(key),
             "rail_section": normalize.extract_rail_section(key), "legacy_names": []},
        )  # fmt: skip
        if pool and pool not in item["pool_codes"]:
            item["pool_codes"].append(pool)
        if not normalize.same_text(row.name, key) and row.name not in item["legacy_names"]:
            item["legacy_names"].append(row.name)
    for item in items.values():
        item["pool_codes"] = _sort_pools(item["pool_codes"])
    return {"source": source_name, "approved": False, "items": list(items.values())}


def fixture_from_batch(batch: CleanupBatch) -> dict[str, Any]:
    if batch.status != BatchStatus.APPROVED:
        raise ConflictError("The batch is not approved.", message_bn="ব্যাচটি অনুমোদিত নয়।", code="batch_open")
    items = [_spec(g) for g in batch.groups.filter(decision=Decision.NEW).order_by("key")]
    return {"source": batch.source_name, "approved": True, "items": items}


@transaction.atomic
def import_fixture(actor: User, organization: Organization, data: dict[str, Any], *, demo: bool = False) -> list[Item]:
    """Create the items of a clean list that do not exist yet (found by Bangla name). Returns the ones created. A list
    that BR has not approved (`"approved": false`) is only for the demo seed (D-BR-048 (6)); anywhere else it is
    refused."""
    if data.get("approved") is False and not demo:
        raise ConflictError(
            "This item list is not approved by BR yet.", message_bn="এই আইটেম তালিকা এখনও অনুমোদিত নয়।",
            code="list_not_approved",
        )  # fmt: skip
    have = set(Item.objects.filter(organization=organization).values_list("name_bn", flat=True))
    made = []
    for spec in data["items"]:
        if spec["name_bn"] in have:
            continue
        made.append(_make_item(actor, organization, {**spec, "pool_codes": _with_recovered(spec["pool_codes"])}))
    return made
