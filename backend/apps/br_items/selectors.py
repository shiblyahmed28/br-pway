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
