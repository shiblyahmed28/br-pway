"""br_org: read-only queries. Office scope comes from br_org.selectors once it exists (1.3)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, TypedDict

from django.conf import settings

from apps.inventory.models import StockDocument, StockTransfer
from apps.inventory.models.document import DocumentState
from apps.inventory.models.transfer import TransferState

from .models import Office


class BrConfig(TypedDict):
    demo_mode: bool
    default_lang: str
    logo_url: str


def get_public_config() -> BrConfig:
    """Non-sensitive UI configuration the shell needs before and after sign-in. Nothing office-bound lives here."""
    lang: Any = getattr(settings, "BR_DEFAULT_LANG", "bn")
    return {
        "demo_mode": bool(getattr(settings, "BR_DEMO_MODE", False)),
        "default_lang": lang if lang in ("bn", "en") else "bn",
        "logo_url": str(getattr(settings, "BR_LOGO_URL", "/br/br-logo.png")),
    }


# ---------------------------------------------------------------- offices (1.1)
@dataclass
class OfficeNode:
    office: Office
    children: list[OfficeNode] = field(default_factory=list)


def office_tree(organization_id: Any) -> list[OfficeNode]:
    """The whole office tree of an organization from one query: a list of root nodes, children in `sort, key` order."""
    offices = list(Office.objects.filter(organization_id=organization_id).select_related("level"))
    nodes = {o.pk: OfficeNode(o) for o in offices}
    roots: list[OfficeNode] = []
    for office in offices:
        node = nodes[office.pk]
        if office.parent_id is None:
            roots.append(node)
        else:
            nodes[office.parent_id].children.append(node)
    return roots


def descendants(office: Office) -> list[Office]:
    """Every office under `office`, at any depth (not the office itself). One query, then walked in memory."""
    children_of: dict[Any, list[Office]] = defaultdict(list)
    for row in Office.objects.filter(organization_id=office.organization_id).select_related("level"):
        children_of[row.parent_id].append(row)
    out: list[Office] = []
    stack = list(children_of.get(office.pk, []))
    while stack:
        row = stack.pop()
        out.append(row)
        stack.extend(children_of.get(row.pk, []))
    return out


def is_descendant(candidate: Office, ancestor: Office) -> bool:
    """True if `candidate` sits somewhere under `ancestor`."""
    cursor = candidate
    seen = 0
    while cursor.parent_id is not None and seen < 100:
        if cursor.parent_id == ancestor.pk:
            return True
        cursor = cursor.parent  # type: ignore[assignment]
        seen += 1
    return False


def office_by_key(organization_id: Any, key: str) -> Office | None:
    return Office.objects.filter(organization_id=organization_id, key=key).select_related("level", "parent").first()


_OPEN_TRANSFER = (
    TransferState.DRAFT,
    TransferState.APPROVED,
    TransferState.DISPATCHED,
    TransferState.PARTIALLY_RECEIVED,
)


def has_open_documents(office: Office) -> bool:
    """A draft stock document, or a transfer that is not finished, at the office's store."""
    if office.warehouse_id is None:
        return False
    if StockDocument.objects.filter(
        organization_id=office.organization_id, warehouse_id=office.warehouse_id, state=DocumentState.DRAFT
    ).exists():
        return True
    from django.db.models import Q

    return StockTransfer.objects.filter(
        Q(source_warehouse_id=office.warehouse_id) | Q(destination_warehouse_id=office.warehouse_id),
        organization_id=office.organization_id,
        state__in=_OPEN_TRANSFER,
    ).exists()
