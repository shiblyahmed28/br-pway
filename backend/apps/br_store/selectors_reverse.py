"""br_store: read-only queries of the reversals (13.1)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from django.db.models import QuerySet

from core.organizations.models import Organization

from .models import ReversalRequest


def reversals(organization: Organization, offices: Any, *, stage: str = "", office: str = "") -> QuerySet[Any]:
    rows = ReversalRequest.objects.filter(organization=organization, office__in=offices).select_related(
        "office", "transaction", "reversal", "created_by"
    )
    if stage:
        rows = rows.filter(stage=stage)
    if office:
        rows = rows.filter(office__key=office)
    return rows.order_by("-created_at")


def row(x: ReversalRequest, user: Any) -> dict[str, Any]:
    return {
        "id": str(x.pk),
        "kind": x.kind,
        "paper_id": str(x.paper_id),
        "number": x.number,
        "office": x.office.key,
        "reason": x.reason,
        "stage": x.stage,
        "note": x.note,
        "reversal_number": x.reversal.number if x.reversal else "",
        "asked_by": x.created_by.display_name if x.created_by else "",
        "is_writer": x.created_by_id == user.pk,
        "created_at": x.created_at,
    }


def with_reversals(organization: Organization, kind: str, rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The rows of a list of papers, each with `reversal`: the newest request about it (its stage, and the number of the
    reversing entry), or None. One query for the page."""
    page = list(rows)
    found: dict[str, dict[str, Any]] = {}
    ids = [x["id"] for x in page]
    for x in (
        ReversalRequest.objects.filter(organization=organization, kind=kind, paper_id__in=ids)
        .select_related("reversal")
        .order_by("created_at")
    ):
        number = x.reversal.number if x.reversal else ""
        found[str(x.paper_id)] = {"stage": x.stage, "number": number, "reason": x.reason}
    for one in page:
        one["reversal"] = found.get(str(one["id"]))
    return page
