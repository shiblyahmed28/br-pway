# ruff: noqa: E501
"""br_store: the approvals inbox of BR (4.8): every pending step that waits for the caller in core's approval engine,
whatever the document type, with the store, a short detail line, why the caller is asked and how long it has waited."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from django.utils import timezone

from apps.br_org.models import Office
from apps.workflow import registry
from apps.workflow import selectors as workflow_selectors
from apps.workflow.models import ApprovalInstance
from core.accounts.models import User
from core.organizations.models import Organization

from .models import AuditSheet, BrDamage, BrReceiptInfo, PoolTransfer


def _detail(organization: Organization, instance: ApprovalInstance) -> str:
    """One line about the document. Types BR owns say what they are about; others show their number."""
    pk = instance.document_id
    if instance.document_type == "br_audit":
        sheet = AuditSheet.objects.filter(organization=organization, pk=pk).first()
        if sheet:
            from .services_audit import differences

            return f"{sheet.ref_no} · {sheet.lines.count()} lines · {len(differences(sheet))} differences"
    elif instance.document_type == "br_damage":
        d = BrDamage.objects.filter(organization=organization, document_id=pk).first()
        if d and (first := d.document.lines.select_related("item").first()):
            return f"{first.item.code} · {sum((x.qty for x in d.document.lines.all()), Decimal(0)).normalize():f} · {d.reason_bn}"
    elif instance.document_type == "br_pool_move":
        m = PoolTransfer.objects.filter(organization=organization, document_id=pk).first()
        if m and (first := m.document.lines.select_related("item").first()):
            return f"{first.item.code} · {sum((x.qty for x in m.document.lines.all()), Decimal(0)).normalize():f} · {m.reason_bn}"
    elif instance.document_type in ("br_stock_in_incharge", "br_stock_in"):
        info = BrReceiptInfo.objects.filter(organization=organization, document_id=pk).first()
        if info:
            lines = list(info.document.lines.all())
            total = sum((x.qty * (x.unit_cost or Decimal(0)) for x in lines), Decimal(0))
            who = info.from_whom or info.get_kind_display()
            paper = f"{info.voucher_no} · " if info.voucher_no else ""
            return f"{paper}{who} · {len(lines)} lines · ৳{total.quantize(Decimal('0.01')):,}"
    elif instance.document_type == "br_return_reopen":
        from apps.br_reports.models import MonthlyReturn
        from apps.br_reports.services import month_label

        r = MonthlyReturn.objects.filter(organization=organization, pk=pk).select_related("office").first()
        if r:
            return f"{r.office.display_code} · {month_label(r.year, r.month)} · {r.reopen_reason}"
    return instance.document_number


def _why(instance: ApprovalInstance) -> dict[str, Any]:
    steps = instance.steps or []
    step = steps[instance.current_step] if instance.current_step < len(steps) else {}
    return {
        "step": instance.current_step + 1,
        "of": len(steps),
        "resolver": step.get("resolver", ""),
        "mode": step.get("mode", ""),
    }


def inbox(user: User, organization: Organization, *, document_type: str = "") -> list[dict[str, Any]]:
    queryset = workflow_selectors.inbox(user, organization)
    if document_type:
        queryset = queryset.filter(document_type=document_type)
    instances = list(queryset)
    offices = {
        o.warehouse_id: o
        for o in Office.objects.filter(
            organization=organization, warehouse_id__in=[i.warehouse_id for i in instances if i.warehouse_id]
        )
    }
    now = timezone.now()
    out = []
    for i in instances:
        kind = registry.get(i.document_type)
        office = offices.get(i.warehouse_id)
        since = i.reminded_at or i.updated_at
        out.append(
            {
                "id": str(i.pk), "type": i.document_type, "type_name_en": kind.name_en if kind else i.document_type,
                "type_name_bn": kind.name_bn if kind else i.document_type, "number": i.document_number,
                "document_id": str(i.document_id), "office": office.key if office else "", "office_name_bn": office.name_bn if office else "",
                "office_name_en": office.name_en if office else "", "detail": _detail(organization, i),
                "requester": i.requester.display_name if i.requester else "", "why": _why(i),
                "waiting_minutes": int((now - since).total_seconds() // 60), "created_at": i.created_at,
                "link": kind.link(i.document_id) if kind else "",
            }
        )  # fmt: skip
    return out


_ = uuid
