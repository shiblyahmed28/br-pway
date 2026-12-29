# ruff: noqa: E501
"""br_purchase: read side. Everything starts from the offices the caller reaches with `br.pr.view`."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from django.db.models import QuerySet

from apps.br_org import selectors as org_selectors
from apps.masterdata import selectors as masterdata_selectors
from apps.workflow.models import ApprovalInstance, InstanceStatus
from core.accounts.models import User
from core.audit.models import AuditLog
from core.organizations.models import Organization

from . import selectors_steps
from .models import OPEN_FOR_SUPPLY, PrStatus, PurchaseRequisition
from .services import TYPE, VIEW, line_done


def prs(actor: User, organization: Organization) -> QuerySet[PurchaseRequisition]:
    return (
        PurchaseRequisition.objects.filter(
            organization=organization, office__in=org_selectors.office_qs(actor, organization, VIEW)
        )
        .select_related("office")
        .prefetch_related("lines")
    )


def _progress(pr: PurchaseRequisition) -> dict[str, Any]:
    lines = list(pr.lines.all())
    approved = sum(((x.approved_qty if x.approved_qty is not None else x.qty) for x in lines), Decimal(0))
    got = sum((min(x.qty_received, x.approved_qty if x.approved_qty is not None else x.qty) for x in lines), Decimal(0))
    return {"approved_total": approved, "received_total": got, "percent": int(got * 100 / approved) if approved else 0}


def row(pr: PurchaseRequisition, now: dict[str, Any] | None = None) -> dict[str, Any]:
    lines = pr.lines.all()
    return {
        "id": str(pr.pk), "no": pr.no, "office": {"key": pr.office.key, "name_bn": pr.office.name_bn, "name_en": pr.office.name_en},
        "status": pr.status, "justification": pr.justification, "est_total": pr.est_total, "note": pr.note,
        "closed_reason": pr.closed_reason, "created_at": pr.created_at, "lines_count": len(lines), **_progress(pr),
        "missing_rates": sum(1 for x in lines if x.est_rate is None and (x.approved_qty is None or x.approved_qty > 0)),
        "waiting": now,
    }  # fmt: skip


def detail(actor: User, organization: Organization, pr: PurchaseRequisition) -> dict[str, Any]:
    pending = ApprovalInstance.objects.filter(
        organization=organization, document_type=TYPE, document_id=pr.pk, status=InstanceStatus.PENDING
    ).first()
    trail = (
        AuditLog.objects.for_org(organization)
        .filter(object_type__endswith="purchaserequisition", object_id=pr.pk)
        .order_by("at", "id")
    )
    return {
        **row(pr, selectors_steps.waiting(organization, [pr]).get(pr.pk)),
        "lines": [
            {"line_no": x.line_no, "item": str(x.item_id), "item_code": x.item.code, "item_name_bn": x.item.name_bn, "item_name_en": x.item.name_en,
             "uom": x.item.base_uom.code, "pool": x.pool.code, "qty": x.qty, "approved_qty": x.approved_qty, "est_rate": x.est_rate,
             "qty_received": x.qty_received, "done": pr.status in (*OPEN_FOR_SUPPLY, PrStatus.CLOSED) and line_done(x)}
            for x in pr.lines.select_related("item__base_uom", "pool").order_by("line_no")
        ],
        "can_approve": bool(pending and actor.pk in pending.waiting_on),
        "waiting_on": [str(u) for u in pending.waiting_on] if pending else [],
        "steps": selectors_steps.steps_of(organization, pr),
        "timeline": [{"at": x.at, "action": x.action.rsplit(".", 1)[-1], "actor": str(x.actor_id) if x.actor_id else None} for x in trail],
    }  # fmt: skip


def open_lines(organization: Organization, office: Any) -> list[dict[str, Any]]:
    """The lines of this store's PRs that still wait for supply (the stock-in 'against PR' picker)."""
    found = []
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    for pr in PurchaseRequisition.objects.filter(
        organization=organization, office=office, status__in=OPEN_FOR_SUPPLY
    ).order_by("created_at"):
        lines = [
            {
                "item": str(x.item_id),
                "item_code": x.item.code,
                "item_name_bn": x.item.name_bn,
                "item_name_en": x.item.name_en,
                "pool": x.pool.code,
                "uom": x.item.base_uom.code,
                "ft_in": x.item.base_uom.code in ft_in,
                "approved_qty": x.approved_qty,
                "qty_received": x.qty_received,
                "remaining": (x.approved_qty or Decimal(0)) - x.qty_received,
                "est_rate": x.est_rate,
            }
            for x in pr.lines.select_related("item__base_uom").order_by("line_no")
            if not line_done(x)
        ]
        if lines:
            found.append({"no": pr.no, "justification": pr.justification, "lines": lines})
    return found


_ = uuid
