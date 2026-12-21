"""br_items reads. Office-bound reads take the offices the caller reaches (br_org.selectors)."""

from __future__ import annotations

import uuid
from decimal import Decimal

from django.db.models import Q, QuerySet

from apps.br_org.models import Office
from apps.masterdata.models import Item
from core.organizations.models import Organization

from .models import BrItemProfile, CleanupBatch, CleanupGroup, CleanupRow, ItemOfficeSetting, ReorderLevel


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

    base = Item.objects.filter(organization=organization, is_active=True).select_related("br_profile", "base_uom")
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
             "unit": item.base_uom.code, "pools": pools.get(item.pk, []),
             "gauge": profile.gauge if profile else "NA", "rail_section": profile.rail_section if profile else "",
             "sanction_scale_default": profile.sanction_scale_default if profile else None,
             "reorder_default": reorder.get(item.pk), "docs": docs.get(item.pk, 0)}
        )  # fmt: skip
    return rows
