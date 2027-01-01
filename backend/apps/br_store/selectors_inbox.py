# ruff: noqa: E501
"""br_store: the approvals inbox of BR (4.8): every pending step that waits for the caller in core's approval engine,
whatever the document type, with the store, a short detail line, why the caller is asked and how long it has waited."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from django.db.models import Count
from django.utils import timezone

from apps.br_items.selectors import said_qty
from apps.br_org.models import Office
from apps.br_reports.numwords import bn_digits, money
from apps.workflow import registry
from apps.workflow import selectors as workflow_selectors
from apps.workflow.models import ApprovalInstance
from apps.workflow.services import engine
from core.accounts.models import User
from core.audit.models import AuditLog
from core.organizations.models import Organization

from .models import AuditSheet, BrDamage, BrIssueInfo, BrReceiptInfo, BrReqInfo, BrReturn, PoolTransfer, ReversalRequest
from .selectors_status import names

Text = tuple[str, str]  # Bangla, English

REVERSED_KIND = {  # the wording of the reversal tab (i18n br-store.json, rev.kind)
    "stock_in": ("স্টক ইন", "Stock in"),
    "direct_out": ("সরাসরি স্টক আউট", "Direct stock out"),
    "requisition_issue": ("চাহিদাপত্রের ইস্যু", "Issue on a requisition"),
    "return": ("ফেরত", "Return"),
    "damage": ("ক্ষতি", "Damage"),
    "category_move": ("ক্যাটাগরি স্থানান্তর", "Category move"),
    "count": ("গণনা", "Count"),
}
KIND_BN = {  # the wording of the stock-in screen (i18n br-store.json)
    "AGAINST_PR": "ক্রয় চাহিদার বিপরীতে",
    "PROJECT": "প্রকল্প থেকে প্রাপ্ত",
    "CONTRACT": "চুক্তি থেকে প্রাপ্ত",
    "SECTION_REHAB": "সেকশন পুনর্বাসন থেকে",
    "RECOVERED": "কাজ শেষে উদ্ধার (রিলিজ)",
    "DIRECT": "সরাসরি স্টক ইন",
}


def _lines_text(lines: list[Any], reason: str) -> Text | None:
    if not lines:
        return None
    held: dict[str, Decimal] = {}  # one item may come from several places; two items are never added up
    for x in lines:
        held[x.item.code] = held.get(x.item.code, Decimal(0)) + x.qty
    code, first = next(iter(held.items()))
    qty, more = f"{first.normalize():f}", len(held) - 1
    return (
        " · ".join(x for x in (code, bn_digits(qty), f"আরও {bn_digits(more)}টি" if more else "", reason) if x),
        " · ".join(x for x in (code, qty, f"{more} more" if more else "", reason) if x),
    )


def purchase_total(total: Decimal, rates: list[Decimal | None]) -> Text:
    """The estimate of a purchase requisition, and how many items have no rate and are not in it."""
    taka = f"৳{money(total)}"
    if missing := sum(1 for x in rates if x is None):  # the CE is asked for this reason, whatever the others cost
        return f"{bn_digits(taka)}, দর নেই: {bn_digits(str(missing))}টি মাল", f"{taka}, no rate: {missing}"
    return bn_digits(taka), taka


def _details(organization: Organization, instances: list[ApprovalInstance]) -> dict[uuid.UUID, Text]:
    """What each document is about, in both languages: one query per document type, not per row (review 4 N3). The
    audit type still counts differences per sheet, as that needs the lines of each. Other types show their number."""
    ids: dict[str, list[uuid.UUID]] = {}
    for i in instances:
        ids.setdefault(i.document_type, []).append(i.document_id)
    out: dict[uuid.UUID, Text] = {}
    for kind, model in (("br_damage", BrDamage), ("br_pool_move", PoolTransfer)):
        for row in (
            model.objects.filter(organization=organization, document_id__in=ids.get(kind, []))
            .select_related("document")
            .prefetch_related("document__lines__item")
        ):
            if text := _lines_text(list(row.document.lines.all()), row.reason_bn):
                out[row.document_id] = text
    for unused in BrReturn.objects.filter(
        organization=organization, pk__in=ids.get("br_unused_return", [])
    ).select_related("line__item__base_uom", "item__base_uom"):
        out[unused.pk] = (
            " · ".join(
                x for x in (unused.what.code, said_qty(unused.qty, unused.what.base_uom, "bn"), unused.reason) if x
            ),
            " · ".join(
                x for x in (unused.what.code, said_qty(unused.qty, unused.what.base_uom, "en"), unused.reason) if x
            ),
        )
    for back in ReversalRequest.objects.filter(organization=organization, pk__in=ids.get("br_reversal", [])):
        name_bn, name_en = REVERSED_KIND[back.kind]
        out[back.pk] = (f"{name_bn} · {back.reason}", f"{name_en} · {back.reason}")
    if transfers := ids.get("br_transfer_dispatch", []) + ids.get("br_transfer_shortage", []):
        from apps.br_transfer.models import TransferOrderInfo

        for o in (
            TransferOrderInfo.objects.filter(organization=organization, pk__in=transfers)
            .select_related("source", "destination")
            .prefetch_related("lines__item__base_uom")
        ):
            every = list(o.lines.all())
            missing = [x for x in every if x.qty_short + x.qty_damaged > 0] or every
            counts = [(x.qty_short + x.qty_damaged) or x.qty for x in missing[:2]]
            said = [
                "; ".join(
                    f"{x.item.code} · {said_qty(n, x.item.base_uom, lang)}"
                    for x, n in zip(missing, counts, strict=False)
                )
                for lang in ("bn", "en")
            ]
            more = len(missing) - len(counts)
            out[o.pk] = (
                f"{o.source.name_bn} → {o.destination.name_bn} · {said[0]}"
                + (f" (আরও {bn_digits(str(more))}টি)" if more else ""),
                f"{o.source.name_en or o.source.name_bn} → {o.destination.name_en or o.destination.name_bn} · {said[1]}"
                + (f" (and {more} more)" if more else ""),
            )
    wanted = ids.get("br_stock_in_incharge", []) + ids.get("br_stock_in", [])
    for info in (
        BrReceiptInfo.objects.filter(organization=organization, document_id__in=wanted)
        .select_related("document")
        .prefetch_related("document__lines")
    ):
        lines = list(info.document.lines.all())
        total = sum((x.qty * (x.unit_cost or Decimal(0)) for x in lines), Decimal(0))
        paper = f"{info.voucher_no} · " if info.voucher_no else ""
        out[info.document_id] = (
            f"{paper}{info.from_whom or KIND_BN[info.kind]} · {bn_digits(len(lines))} লাইন · ৳{bn_digits(money(total))}",
            f"{paper}{info.from_whom or info.get_kind_display()} · {len(lines)} {'line' if len(lines) == 1 else 'lines'} · ৳{money(total)}",
        )
    for req in (
        BrReqInfo.objects.filter(organization=organization, requisition_id__in=ids.get("requisition", []))
        .select_related("requester_employee", "gang")
        .prefetch_related("requisition__lines__item__base_uom")
    ):
        asked, person, gang = list(req.requisition.lines.all()), req.requester_employee, req.gang
        if not asked:
            continue
        first, more = asked[0], len(asked) - 1
        what_bn, what = (
            f"{first.item.code} · {said_qty(first.base_qty, first.item.base_uom, lang)}" for lang in ("bn", "en")
        )
        out[req.requisition_id] = (
            " · ".join(
                x
                for x in (
                    person.name_bn if person else "",
                    f"গ্যাং {bn_digits(gang.number)}" if gang else "",
                    what_bn,
                    f"আরও {bn_digits(more)}টি" if more else "",
                )
                if x
            ),
            " · ".join(
                x
                for x in (
                    (person.name_en or person.name_bn) if person else "",
                    f"Gang {gang.number}" if gang else "",
                    what,
                    f"{more} more" if more else "",
                )
                if x
            ),
        )
    if sheets := ids.get("br_audit", []):
        from .services_audit import differences

        for sheet in AuditSheet.objects.filter(organization=organization, pk__in=sheets).annotate(n=Count("lines")):
            found = len(differences(sheet))
            out[sheet.pk] = (
                f"{bn_digits(sheet.n)} লাইন · {bn_digits(found)}টি পার্থক্য",
                f"{sheet.n} lines · {found} differences",
            )
    if returns := ids.get("br_return_reopen", []):
        from apps.br_reports.models import MonthlyReturn
        from apps.br_reports.services import month_label

        for r in MonthlyReturn.objects.filter(organization=organization, pk__in=returns).select_related("office"):
            out[r.pk] = (
                f"{r.office.name_bn} · {month_label(r.year, r.month)} · {r.reopen_reason}",
                f"{r.office.name_en} · {month_label(r.year, r.month, 'en')} · {r.reopen_reason}",
            )
    if purchases := ids.get("br_pr", []):
        from apps.br_purchase.models import PurchaseRequisition

        for pr in PurchaseRequisition.objects.filter(organization=organization, pk__in=purchases).prefetch_related(
            "lines"
        ):
            taka_bn, taka = purchase_total(pr.est_total, [x.est_rate for x in pr.lines.all()])
            out[pr.pk] = (f"{pr.justification} · {taka_bn}", f"{pr.justification} · {taka}")
    issues = ids.get("br_direct_out_incharge", []) + ids.get("br_direct_out_tier", [])
    for issue in (
        BrIssueInfo.objects.filter(organization=organization, document_id__in=issues)
        .select_related("document", "employee")
        .prefetch_related("document__lines__item")
    ):  # who takes what: the document has no number before it is posted
        if text := _lines_text(list(issue.document.lines.all()), issue.work_desc_bn):
            person = issue.employee
            out[issue.document_id] = (
                f"{person.name_bn} · {text[0]}" if person else text[0],
                f"{person.name_en or person.name_bn} · {text[1]}" if person else text[1],
            )
    tier = ids.get("br_direct_out_tier", [])
    if tier:  # why a line without a quantity excess is here: its value limit could not be checked (D-BR-078)
        for log in AuditLog.objects.for_org(organization).filter(
            object_id__in=tier, action="br_store.direct_out.over_limit"
        ):
            if codes := (log.changes or {}).get("after", {}).get("cost_unknown"):
                names = ", ".join(codes)
                out[log.object_id] = (
                    f"{names} · মূল্য জানা নেই (মূল্যসীমা যাচাই হয়নি)",
                    f"{names} · cost unknown (the value limit was not checked)",
                )
    return out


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
    return rows(list(queryset), organization)


# stock documents get their number when they are posted; until then the engine only knows an English working title
NO_NUMBER = {
    "br_direct_out_incharge", "br_direct_out_tier", "br_stock_in_incharge", "br_stock_in", "br_damage", "br_pool_move",
}  # fmt: skip


def rows(instances: list[ApprovalInstance], organization: Organization) -> list[dict[str, Any]]:
    offices = {
        o.warehouse_id: o
        for o in Office.objects.filter(
            organization=organization, warehouse_id__in=[i.warehouse_id for i in instances if i.warehouse_id]
        )
    }
    now = timezone.now()
    details = _details(organization, instances)
    senders = names({i.requester_id for i in instances if i.requester_id})
    out = []
    for i in instances:
        kind = registry.get(i.document_type)
        office = offices.get(i.warehouse_id)
        since = engine.waiting_since(i)
        sender = senders.get(i.requester_id, {}) if i.requester_id else {}
        about_bn, about_en = details.get(i.document_id, (i.document_number, i.document_number))
        out.append(
            {
                "id": str(i.pk), "type": i.document_type, "type_name_en": kind.name_en if kind else i.document_type,
                "type_name_bn": kind.name_bn if kind else i.document_type, "number": "" if i.document_type in NO_NUMBER else i.document_number,
                "document_id": str(i.document_id), "office": office.key if office else "", "office_name_bn": office.name_bn if office else "",
                "office_name_en": office.name_en if office else "", "detail_bn": about_bn, "detail_en": about_en,
                "requester_bn": sender.get("by_bn", ""), "requester_en": sender.get("by_en", ""), "why": _why(i),
                "waiting_minutes": int((now - since).total_seconds() // 60), "created_at": i.created_at,
                "link": kind.link(i.document_id) if kind else "",
            }
        )  # fmt: skip
    return out
