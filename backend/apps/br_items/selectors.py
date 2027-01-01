# ruff: noqa: E501
"""br_items reads. Office-bound reads take the offices the caller reaches (br_org.selectors)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from decimal import Decimal

from django.db.models import Q, QuerySet

from apps.br_org.models import Office
from apps.masterdata.models import UOM, DisplayFormat, Item
from core.common.digits import bangla_digits
from core.common.lengths import format_ft_in
from core.organizations.models import Organization

from .cleanup import normalize
from .models import (
    BrItemProfile,
    CleanupBatch,
    CleanupGroup,
    CleanupRow,
    ItemOfficeSetting,
    OpeningLine,
    OpeningSession,
    ReorderLevel,
)


def item_of(organization: Organization, item_id: uuid.UUID) -> Item | None:
    return Item.objects.filter(organization=organization, pk=item_id).first()


def profile_of(item: Item) -> BrItemProfile | None:
    return BrItemProfile.objects.filter(item=item).first()


def office_settings(item: Item, offices: QuerySet[Office]) -> QuerySet[ItemOfficeSetting]:
    return (
        ItemOfficeSetting.objects.filter(item=item, office__in=offices).select_related("office").order_by("office__key")
    )


def reorder_levels(item: Item, offices: QuerySet[Office], *, everything: bool) -> QuerySet[ReorderLevel]:
    """The defaults (office empty) only for someone who reaches the whole organization; office rows in reach."""
    reach = Q(office__in=offices) | (Q(office__isnull=True) if everything else Q(pk__in=[]))
    return (
        ReorderLevel.objects.filter(reach, item=item)
        .select_related("pool", "office")
        .order_by("pool__sort", "office__key")
    )


def reorder_level(item_id: uuid.UUID, pool_id: uuid.UUID, office_id: uuid.UUID | None) -> Decimal | None:
    """Office and pool first, then the default for the pool, else none."""
    default: Decimal | None = None
    for row_office, level in ReorderLevel.objects.filter(item_id=item_id, pool_id=pool_id).values_list(
        "office_id", "level"
    ):
        if row_office is None:
            default = level
        elif row_office == office_id:
            return level
    return default


def sanction_scale(item_id: uuid.UUID, office_id: uuid.UUID | None) -> Decimal | None:
    """The office's own value when it has one, else the item's default, else none."""
    if office_id is not None:
        own = (
            ItemOfficeSetting.objects.filter(item_id=item_id, office_id=office_id)
            .values_list("sanction_scale", flat=True)
            .first()
        )
        if own is not None:
            return own
    return BrItemProfile.objects.filter(item_id=item_id).values_list("sanction_scale_default", flat=True).first()


def scale_lookup(
    item_ids: set[uuid.UUID], office_ids: set[uuid.UUID]
) -> Callable[[uuid.UUID, uuid.UUID | None], Decimal | None]:
    """`sanction_scale` for many rows at the cost of two queries: the office's own value, else the item's default."""
    own: dict[tuple[uuid.UUID, uuid.UUID | None], Decimal | None] = {
        (i, o): v
        for i, o, v in ItemOfficeSetting.objects.filter(item_id__in=item_ids, office_id__in=office_ids).values_list(
            "item_id", "office_id", "sanction_scale"
        )
    }
    defaults = dict(BrItemProfile.objects.filter(item_id__in=item_ids).values_list("item_id", "sanction_scale_default"))

    def find(item_id: uuid.UUID, office_id: uuid.UUID | None) -> Decimal | None:
        value = own.get((item_id, office_id))
        return value if value is not None else defaults.get(item_id)

    return find


def level_lookup(item_ids: set[uuid.UUID]) -> Callable[[uuid.UUID, uuid.UUID, uuid.UUID | None], Decimal | None]:
    """`reorder_level` for many rows at the cost of one query."""
    rows: dict[tuple[uuid.UUID, uuid.UUID], list[tuple[uuid.UUID | None, Decimal]]] = {}
    for item, pool, office, level in ReorderLevel.objects.filter(item_id__in=item_ids).values_list(
        "item_id", "pool_id", "office_id", "level"
    ):
        rows.setdefault((item, pool), []).append((office, level))

    def find(item_id: uuid.UUID, pool_id: uuid.UUID, office_id: uuid.UUID | None) -> Decimal | None:
        default: Decimal | None = None
        for row_office, level in rows.get((item_id, pool_id), []):
            if row_office is None:
                default = level
            elif row_office == office_id:
                return level
        return default

    return find


# ---------------------------------------------------------------- the clean-up (3.2)
def batches(organization: Organization) -> QuerySet[CleanupBatch]:
    return CleanupBatch.objects.filter(organization=organization).order_by("-created_at")


def batch_of(organization: Organization, batch_id: uuid.UUID) -> CleanupBatch | None:
    return CleanupBatch.objects.filter(organization=organization, pk=batch_id).first()


def groups_of(batch: CleanupBatch, *, flagged: bool = False, q: str = "") -> QuerySet[CleanupGroup]:
    queryset = batch.groups.select_related("merge_item", "item")
    if flagged:
        queryset = queryset.filter(flagged=True)
    if q.strip():
        queryset = queryset.filter(Q(name_bn__icontains=q.strip()) | Q(rows__raw_name__icontains=q.strip())).distinct()
    return queryset.order_by("key")


def similar_groups(batch: CleanupBatch) -> dict[str, list[str]]:
    """Per name of the batch: the other names that look like the same item spelled otherwise. A group left out counts no
    more; the whole batch is compared, whatever the screen filters."""
    return normalize.similar_names(batch.groups.exclude(decision="SKIP").values_list("name_bn", flat=True))


def variants_of(group_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[dict[str, str]]]:
    """The distinct raw spellings of each group, with the pool and grade of the line they came from."""
    found: dict[uuid.UUID, list[dict[str, str]]] = {}
    for row in CleanupRow.objects.filter(group_id__in=group_ids).order_by("line_no"):
        found.setdefault(row.group_id, []).append(
            {"line": str(row.line_no), "raw_name": row.raw_name, "pool": row.pool_code, "grade": row.grade_code,
             "condition": row.raw_condition, "flag": row.flag_reason}
        )  # fmt: skip
    return found


# ---------------------------------------------------------------- the item master screen (3.3)
def similar_items(organization: Organization, name: str, *, limit: int = 5) -> list[dict[str, str]]:
    """Items whose clean name (or a remembered old spelling) equals this name once the clean-up rules are applied.
    Used before an item is created: a hit means "merge or really new?"."""
    from .cleanup import normalize

    clean = normalize.normalize_name(name).name
    if not clean:
        return []
    found: list[dict[str, str]] = []
    candidates = Item.objects.filter(organization=organization).filter(
        Q(name_bn__icontains=clean[:12]) | Q(br_profile__legacy_names__overlap=[name, clean])
    )
    for item in candidates.select_related("br_profile")[:200]:
        legacy = item.br_profile.legacy_names if hasattr(item, "br_profile") else []
        own = normalize.normalize_name(item.name_bn).name
        if own == clean or normalize.same_text(own, clean):
            how = "same"
        elif any(normalize.normalize_name(old).name == clean for old in legacy):
            how = "old_spelling"
        else:
            continue
        found.append(
            {"id": str(item.pk), "code": item.code, "name_bn": item.name_bn, "name_en": item.name_en, "match": how}
        )
        if len(found) >= limit:
            break
    return found


def item_master(
    organization: Organization, *, q: str = "", pool: str = "", gauge: str = ""
) -> tuple[QuerySet[Item], dict[str, int]]:
    """The rows of the item master with BR attributes, and the KPI numbers (always over the whole list)."""
    from apps.inventory.models import ItemPool
    from core.files.models import Attachment

    base = Item.objects.filter(organization=organization, is_active=True).select_related(
        "br_profile", "base_uom", "category"
    )
    kpis = {
        "items": base.count(),
        "with_pools": base.filter(pk__in=ItemPool.objects.filter(organization=organization).values("item_id")).count(),
        "with_sanction": base.filter(br_profile__sanction_scale_default__isnull=False).count(),
        "with_papers": len(
            set(
                Attachment.objects.filter(
                    organization=organization, owner_type="masterdata.item", is_active=True
                ).values_list("owner_id", flat=True)
            )
        ),
    }
    rows = base
    if q.strip():
        rows = rows.filter(
            Q(name_bn__icontains=q.strip()) | Q(name_en__icontains=q.strip()) | Q(code__icontains=q.strip())
        )
    if pool:
        rows = rows.filter(pk__in=ItemPool.objects.filter(organization=organization, pool__code=pool).values("item_id"))
    if gauge:
        rows = rows.filter(br_profile__gauge=gauge)
    return rows.order_by("code"), kpis


def master_rows(organization: Organization, items: list[Item]) -> list[dict[str, object]]:
    """The item master rows: pools, BR attributes, default reorder level (one number: the largest default across
    pools) and the number of attached papers."""
    from apps.inventory.models import ItemPool
    from core.files.models import Attachment

    ids = [i.pk for i in items]
    pools: dict[uuid.UUID, list[str]] = {}
    for item_id, code in (
        ItemPool.objects.filter(item_id__in=ids).order_by("pool__code").values_list("item_id", "pool__code")
    ):
        pools.setdefault(item_id, []).append(code)
    reorder: dict[uuid.UUID, Decimal] = {}
    for item_id, level in ReorderLevel.objects.filter(item_id__in=ids, office__isnull=True).values_list(
        "item_id", "level"
    ):
        reorder[item_id] = max(level, reorder.get(item_id, level))
    docs: dict[uuid.UUID, int] = {}
    for owner in Attachment.objects.filter(
        organization=organization, owner_type="masterdata.item", owner_id__in=ids, is_active=True
    ).values_list("owner_id", flat=True):
        docs[owner] = docs.get(owner, 0) + 1
    rows: list[dict[str, object]] = []
    for item in items:
        profile = getattr(item, "br_profile", None)
        rows.append(
            {"id": item.pk, "code": item.code, "name_bn": item.name_bn, "name_en": item.name_en,
             "unit": item.base_uom.code, "group": item.category.code.removeprefix("PW-"), "pools": pools.get(item.pk, []),
             "gauge": profile.gauge if profile else "NA", "rail_section": profile.rail_section if profile else "",
             "sanction_scale_default": profile.sanction_scale_default if profile else None,
             "reorder_default": reorder.get(item.pk), "docs": docs.get(item.pk, 0)}
        )  # fmt: skip
    return rows


# ---------------------------------------------------------------- opening stock (3.4)
def opening_items(organization: Organization, office: Office) -> list[tuple[Item, set[uuid.UUID]]]:
    """The active items this office has not switched off, each with the pools it may be held in (empty: every pool)."""
    from apps.inventory.models import ItemPool

    off = ItemOfficeSetting.objects.filter(organization=organization, office=office, is_enabled=False).values("item_id")
    items = list(
        Item.objects.filter(organization=organization, is_active=True)
        .exclude(pk__in=off)
        .select_related("base_uom")
        .order_by("code")
    )
    allowed: dict[uuid.UUID, set[uuid.UUID]] = {}
    for item_id, pool_id in ItemPool.objects.filter(organization=organization).values_list("item_id", "pool_id"):
        allowed.setdefault(item_id, set()).add(pool_id)
    return [(item, allowed.get(item.pk, set())) for item in items]


def opening_grid(
    organization: Organization, office: Office, *, q: str = "", pool: str = "", page: int = 1, size: int = 25
) -> dict[str, object]:
    """One page of the entry grid: the items (with their allowed pools and the unit), and the progress over all of them."""
    from apps.inventory.models import StockPool
    from apps.masterdata import selectors as masterdata_selectors

    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    pools = list(StockPool.objects.for_org(organization))
    pool_codes = {p.pk: p.code for p in pools}
    any_pool = sorted(p.code for p in pools if not p.is_default)  # core's own default category is not a BR one
    rows = opening_items(organization, office)
    filled = set(
        OpeningLine.objects.filter(organization=organization, session__office=office).values_list("item_id", flat=True)
    )
    shown = [
        (item, allowed)
        for item, allowed in rows
        if (not q.strip() or q.strip().lower() in f"{item.code} {item.name_bn} {item.name_en}".lower())
        and (not pool or not allowed or pool in {pool_codes[x] for x in allowed})
    ]
    window = shown[(page - 1) * size : page * size]
    return {
        "progress": {"filled": len(filled & {i.pk for i, _ in rows}), "total": len(rows)},
        "count": len(shown),
        "results": [
            {"id": item.pk, "code": item.code, "name_bn": item.name_bn, "name_en": item.name_en,
             "unit": item.base_uom.code, "ft_in": item.base_uom.code in ft_in,
             "pools": sorted(pool_codes[x] for x in allowed) if allowed else any_pool}
            for item, allowed in window
        ],
    }  # fmt: skip


def opening_detail(organization: Organization, office: Office, user_id: uuid.UUID) -> dict[str, object]:
    """The session of one office as the screen needs it: status, lines, and the approval that waits on it."""
    from . import services_opening as opening

    session = opening.session_of(organization, office)
    base: dict[str, object] = {
        "office": office.key, "office_name_bn": office.name_bn, "office_name_en": office.name_en,
        "id": None, "status": "NONE", "version": 0, "lines": [], "approval": None, "send_back_note": "",
        "submitted_at": None, "approved_at": None, "locked_at": None, "core_document_id": None,
    }  # fmt: skip
    if session is None:
        return base
    lines = [
        {"item": ln.item_id, "item_code": ln.item.code, "pool": ln.pool.code, "grade": ln.grade.code,
         "qty": str(ln.qty), "unit_rate": None if ln.unit_rate is None else str(ln.unit_rate)}
        for ln in session.lines.select_related("item", "pool", "grade")
    ]  # fmt: skip
    instance = opening.current_approval(organization, session)
    approval = None
    if instance is not None:
        approval = {
            "status": instance.status, "current_step": instance.current_step,
            "steps": [{"resolver": step.get("resolver", ""), "approvers": len(step["approvers"])} for step in instance.steps],
            "waiting_on_me": user_id in instance.waiting_on,
        }  # fmt: skip
    return {
        **base, "id": session.pk, "status": session.status, "version": session.version, "lines": lines, "approval": approval,
        "send_back_note": session.send_back_note, "submitted_at": session.submitted_at,
        "approved_at": session.approved_at, "locked_at": session.locked_at, "core_document_id": session.core_document_id,
    }  # fmt: skip


def opening_overview(organization: Organization, offices: QuerySet[Office]) -> list[dict[str, object]]:
    """Every store office in reach with the state of its opening stock."""
    sessions = {s.office_id: s for s in OpeningSession.objects.filter(organization=organization)}
    counts: dict[uuid.UUID, int] = {}
    for session_id in OpeningLine.objects.filter(organization=organization).values_list("session_id", flat=True):
        counts[session_id] = counts.get(session_id, 0) + 1
    rows = []
    for office in offices.filter(warehouse__isnull=False).order_by("key"):
        session = sessions.get(office.pk)
        rows.append(
            {"office": office.key, "name_bn": office.name_bn, "name_en": office.name_en,
             "status": session.status if session else "NONE", "lines": counts.get(session.pk, 0) if session else 0,
             "locked_at": session.locked_at if session else None}
        )  # fmt: skip
    return rows


def unit_bn(unit: UOM) -> str:
    """The unit as a BR paper names it (14.2): in Bangla. The code only when nobody gave a Bangla name."""
    return unit.name_bn or unit.code


def unit_words(unit: UOM) -> dict[str, str]:
    """The unit of a message, in both languages. English uses the short code, as BR does (25 NOS)."""
    return {"uom_bn": unit_bn(unit), "uom_en": unit.code}


def said_qty(qty: Decimal, unit: UOM, lang: str) -> str:
    """A quantity as a message says it: ২৫টি, ২৫ সেট, ৭১২'-৬"; 25 NOS (CO-262). Feet and inches name themselves."""
    is_ft = unit.display_format == DisplayFormat.FT_IN
    number = format_ft_in(qty) if is_ft else f"{qty.normalize():f}"
    if lang != "bn":
        return number if is_ft else f"{number} {unit.code}"
    name = "" if is_ft else unit_bn(unit)
    return bangla_digits(number) + (name if name == "টি" else f" {name}").rstrip()
