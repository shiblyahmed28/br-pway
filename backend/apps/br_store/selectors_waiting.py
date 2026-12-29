# ruff: noqa: E501
"""br_store: what an approver reads before answering (Chrome walk 6): the facts and the item lines of one document that
waits for the caller, whatever its type. Only the people it waits for may open it; for everybody else it is not there.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from django.db.models import Q

from apps.br_reports.numwords import bn_digits, money
from apps.inventory.models import StockGrade, StockPool
from apps.masterdata.models import Item
from apps.workflow import selectors as workflow_selectors
from apps.workflow.models import RequisitionState
from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.organizations.models import Organization

from . import selectors, selectors_inbox, services_limits
from .models import AuditSheet, BrDamage, BrIssueInfo, BrReceiptInfo, BrReqInfo, BrReturn, PoolTransfer, ReversalRequest
from .services_limits import Check
from .services_out import line_checks

LINE_LIMIT = 500  # an opening session may hold many lines; the full list is on its own page
Fact = dict[str, str]


def _fact(key: str, bn: Any, en: Any = None) -> list[Fact]:
    """No fact when there is nothing to say. `key` is the label (i18n `approvals.fact.*`)."""
    text = "" if bn is None else str(bn)
    other = text if en is None else str(en)
    return [{"key": key, "value_bn": text or other, "value_en": other or text}] if text or other else []


def _person(key: str, employee: Any) -> list[Fact]:
    return _fact(key, employee.name_bn, employee.name_en) if employee else []


def _named(key: str, thing: Any) -> list[Fact]:
    return _fact(key, thing.name_bn, thing.name_en) if thing else []


def _km(info: Any) -> list[Fact]:
    if info.km_from is None:
        return []
    text = f"{info.km_from:f}" + (f" - {info.km_to:f}" if info.km_to is not None else "")
    return _fact("km", bn_digits(text), text)


def _gang(gang: Any) -> list[Fact]:
    return _fact("gang", bn_digits(gang.number), gang.number) if gang else []


def _line(item: Any, qty: Decimal, *, pool: Any = None, grade: Any = None, **more: Any) -> dict[str, Any]:
    return {
        "item_code": item.code, "item_name_bn": item.name_bn, "item_name_en": item.name_en, "qty": qty,
        "uom": item.base_uom.code, "pool": pool.code if pool else "",
        "grade": grade.code if grade else "", "note": "", **more,
    }  # fmt: skip


def _document_lines(document: Any) -> list[dict[str, Any]]:
    rows = document.lines.select_related("item__base_uom", "pool", "grade", "to_pool", "to_grade").order_by("line_no")
    return [
        _line(
            x.item, x.qty, pool=x.pool, grade=x.grade, note=x.remarks, unit_cost=x.unit_cost,
            to_pool=x.to_pool.code if x.to_pool else "", to_grade=x.to_grade.code if x.to_grade else "",
        )
        for x in rows[:LINE_LIMIT]
    ]  # fmt: skip


type Found = tuple[list[Fact], list[dict[str, Any]]]


def _limits(checks: Iterable[Check]) -> list[Fact]:
    """The limit of each item, and what the person has drawn this month, so the approver sees what is exceeded."""
    bn, en, seen = [], [], set()
    codes = dict(Item.objects.filter(pk__in={c.line.item for c in checks}).values_list("pk", "code"))
    for check in checks:
        rule, code = check.rule, codes[check.line.item]
        if rule is None or (code, rule.pk) in seen:
            continue
        seen.add((code, rule.pk))
        parts = [(rule.per_issue, "প্রতি ইস্যু", "per issue"), (rule.per_month, "প্রতি মাস", "per month"),
                 (check.used, "এ মাসে নেওয়া", "drawn this month")]  # fmt: skip
        shown = [(f"{value.normalize():f}", per_bn, per_en) for value, per_bn, per_en in parts if value is not None]
        bn.append(f"{code}: " + ", ".join(f"{per_bn} {bn_digits(text)}" for text, per_bn, _ in shown))
        en.append(f"{code}: " + ", ".join(f"{text} {per_en}" for text, _, per_en in shown))
    return _fact("limit", "; ".join(bn), "; ".join(en))


def _direct_out(organization: Organization, pk: uuid.UUID) -> Found | None:
    info = (
        BrIssueInfo.objects.filter(organization=organization)
        .filter(Q(document_id=pk) | Q(pk=pk))
        .select_related("document", "office", "employee", "gang", "work_type")
        .first()
    )
    if info is None:
        return None
    day = f"{info.real_date:%d/%m/%Y}"
    facts = [*_person("receiver", info.employee), *_gang(info.gang), *_named("work", info.work_type), *_km(info),
             *_fact("work_desc", info.work_desc_bn), *_fact("real_date", bn_digits(day), day), *_fact("late_reason", info.late_reason), *_limits(line_checks(info).values())]  # fmt: skip
    return facts, _document_lines(info.document)


def _receipt(organization: Organization, pk: uuid.UUID) -> Found | None:
    info = (
        BrReceiptInfo.objects.filter(organization=organization, document_id=pk)
        .select_related("document", "issue")
        .first()
    )
    if info is None:
        return None
    day = f"{info.received_on:%d/%m/%Y}"
    lines = _document_lines(info.document)
    value = f"৳{money(sum((x['qty'] * (x['unit_cost'] or 0) for x in lines), Decimal(0)))}"
    facts = [*_fact("source", selectors_inbox.KIND_BN[info.kind], info.get_kind_display()), *_fact("from_whom", info.from_whom),
             *_fact("pr", info.pr_ref), *_fact("voucher", info.voucher_no), *_fact("received_on", bn_digits(day), day), *_fact("late_reason", info.late_reason), *_fact("challan", info.issue.challan_no if info.issue else ""),
             *_fact("value", bn_digits(value), value), *_fact("note", info.note)]  # fmt: skip
    return facts, lines


def _move(organization: Organization, pk: uuid.UUID) -> Found | None:
    for model in (BrDamage, PoolTransfer):
        info = model.objects.filter(organization=organization, document_id=pk).select_related("document").first()
        if info is not None:
            return _fact("reason", info.reason_bn), _document_lines(info.document)
    return None


def _requisition(organization: Organization, pk: uuid.UUID) -> Found | None:
    info = (
        BrReqInfo.objects.filter(organization=organization, requisition_id=pk)
        .select_related("requisition", "office", "requester_employee", "gang", "work_type", "collector")
        .first()
    )
    if info is None:
        return None
    facts = [*_person("requester", info.requester_employee), *_gang(info.gang), *_named("work", info.work_type), *_km(info),
             *_fact("work_desc", info.work_desc_bn), *_person("collector", info.collector),
             *_limits(services_limits.check_requisition(info).values())]  # fmt: skip
    rows = info.requisition.lines.select_related("item__base_uom").order_by("line_no")
    draft = info.requisition.state == RequisitionState.DRAFT  # once sent: what an approver before may have cut down
    return facts, [
        _line(x.item, x.base_qty if draft else x.approved_base_qty, note=x.purpose) for x in rows[:LINE_LIMIT]
    ]


def _count(organization: Organization, pk: uuid.UUID) -> Found | None:
    """Only the differences are asked about; what was counted right needs no answer."""
    from .services_audit import differences

    sheet = AuditSheet.objects.filter(organization=organization, pk=pk).first()
    if sheet is None:
        return None
    lines = [
        _line(x.item, (x.counted_qty or Decimal(0)) - x.system_qty, pool=x.pool, grade=x.grade, note=x.reason_bn,
              system_qty=x.system_qty, counted_qty=x.counted_qty)
        for x in differences(sheet)[:LINE_LIMIT]
    ]  # fmt: skip
    return _fact("team", sheet.team_bn), lines


def _purchase(organization: Organization, pk: uuid.UUID) -> Found | None:
    from apps.br_purchase.models import PurchaseRequisition

    pr = PurchaseRequisition.objects.filter(organization=organization, pk=pk).first()
    if pr is None:
        return None
    rows = pr.lines.select_related("item__base_uom", "pool").order_by("line_no")
    total_bn, total = selectors_inbox.purchase_total(pr.est_total, [x.est_rate for x in rows])
    return [*_fact("reason", pr.justification), *_fact("est_total", total_bn, total)], [
        _line(x.item, x.qty if x.approved_qty is None else x.approved_qty, pool=x.pool, unit_cost=x.est_rate)
        for x in rows[:LINE_LIMIT]
    ]


def _transfer(organization: Organization, pk: uuid.UUID) -> Found | None:
    from apps.br_transfer.models import TransferOrderInfo

    info = (
        TransferOrderInfo.objects.filter(organization=organization, pk=pk)
        .select_related("source", "destination", "carrier")
        .first()
    )
    if info is None:
        return None
    facts = [*_named("from_store", info.source), *_named("to_store", info.destination), *_person("carrier", info.carrier),
             *_fact("challan", bn_digits(info.challan_no), info.challan_no), *_fact("order_text", info.order_text_bn)]  # fmt: skip
    lines = list(info.lines.select_related("item__base_uom", "pool", "grade").order_by("line_no"))
    missing = [x for x in lines if x.qty_short + x.qty_damaged > 0]
    for x in missing:  # what the AEN/SAEN decides about, item by item
        short, damaged = (f"{q.normalize():f} {x.item.base_uom.code}" for q in (x.qty_short, x.qty_damaged))
        facts += _fact("short", f"{x.item.code}: {bn_digits(short)}", f"{x.item.code}: {short}") if x.qty_short else []
        facts += (
            _fact("damaged", f"{x.item.code}: {bn_digits(damaged)}", f"{x.item.code}: {damaged}")
            if x.qty_damaged
            else []
        )
        facts += _fact("reason", f"{x.item.code}: {x.reason}")
    return facts, [
        _line(x.item, (x.qty_short + x.qty_damaged) or x.qty, pool=x.pool, grade=x.grade) for x in missing or lines
    ]


def _opening(organization: Organization, pk: uuid.UUID) -> Found | None:
    from apps.br_items.models import OpeningSession

    session = OpeningSession.objects.filter(organization=organization, pk=pk).first()
    if session is None:
        return None
    rows = session.lines.select_related("item__base_uom", "pool", "grade")
    count = rows.count()
    return _fact("line_count", bn_digits(count), count), [
        _line(x.item, x.qty, pool=x.pool, grade=x.grade, unit_cost=x.unit_rate) for x in rows[:LINE_LIMIT]
    ]


def _reopen(organization: Organization, pk: uuid.UUID) -> Found | None:
    from apps.br_reports.models import MonthlyReturn
    from apps.br_reports.services import month_label

    ret = MonthlyReturn.objects.filter(organization=organization, pk=pk).first()
    if ret is None:
        return None
    month = _fact("month", month_label(ret.year, ret.month), month_label(ret.year, ret.month, "en"))
    return [*month, *_fact("reason", ret.reopen_reason)], []


def _reversal(organization: Organization, pk: uuid.UUID) -> Found | None:
    """The paper to undo as its approver saw it, with the reason of the store first."""
    row = ReversalRequest.objects.filter(organization=organization, pk=pk).first()
    if row is None:
        return None
    lines = [
        _line(x.item, x.qty, pool=x.pool, grade=x.grade)
        for x in row.transaction.lines.select_related("item__base_uom", "pool", "grade").order_by("line_no")[
            :LINE_LIMIT
        ]
    ]
    return [*_fact("reversal_of", bn_digits(row.number), row.number), *_fact("reason", row.reason)], lines


def _unused(organization: Organization, pk: uuid.UUID) -> Found | None:
    row = (
        BrReturn.objects.filter(organization=organization, pk=pk)
        .select_related("requisition", "issue__employee", "line__item__base_uom", "item__base_uom")
        .first()
    )
    if row is None:
        return None
    pools = {str(p.pk): p for p in StockPool.objects.for_org(organization)}
    grades = {str(g.pk): g for g in StockGrade.objects.for_org(organization)}
    facts = [*_fact("left_on", bn_digits(row.number), row.number), *_fact("reason", row.reason)]
    return facts, [
        _line(row.what, Decimal(p["qty"]), pool=pools.get(p["pool"]), grade=grades.get(p["grade"])) for p in row.parts
    ]


_READERS = {
    "br_unused_return": _unused,
    "br_reversal": _reversal,
    "br_return_reopen": _reopen,
    "br_direct_out_incharge": _direct_out, "br_direct_out_tier": _direct_out,
    "br_stock_in_incharge": _receipt, "br_stock_in": _receipt,
    "br_damage": _move, "br_pool_move": _move, "requisition": _requisition, "br_audit": _count,
    "br_pr": _purchase, "br_transfer_dispatch": _transfer, "br_transfer_shortage": _transfer, "br_opening": _opening,
}  # fmt: skip


def waiting(user: User, organization: Organization, pk: uuid.UUID) -> dict[str, Any]:
    """The inbox row plus `facts`, `lines` and the attached `papers`. `pk` is the approval or its document (the links of messages carry the
    document). 404 unless it waits for this person."""
    found = workflow_selectors.inbox(user, organization).filter(Q(pk=pk) | Q(document_id=pk)).first()
    if found is None:
        raise NotFoundError()
    row = selectors_inbox.rows([found], organization)[0]
    read = _READERS.get(found.document_type)
    facts, lines = (read(organization, found.document_id) if read else None) or ([], [])
    papers = selectors.papers_of(organization, found.document_id)
    return {**row, "facts": facts, "lines": lines, "papers": papers}
