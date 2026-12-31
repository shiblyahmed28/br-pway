# ruff: noqa: E501
"""br_reports: the ledger as lines (6.5). Every transaction report reads these lines: one per document, item, pool and
grade, signed, with the BR paper behind it (to whom, for what work, voucher) and a category that says what kind of
entry it is. Stock in transit and plain status changes are not store stock and are left out (as in the B.R.E/1730)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import Q
from django.utils import timezone

from apps.br_org import selectors as org_selectors
from apps.br_org.models import Office
from apps.br_store.models import ReceiptKind
from apps.inventory import selectors as inventory
from apps.inventory.models import StockGrade, StockPool
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Item
from core.accounts.models import User
from core.organizations.models import Organization

from .bre1730 import DHAKA, _Papers
from .catalogue import Params

ZERO = Decimal("0")
VIEW = "br.reports.view"
CATEGORY_BN = {
    "opening": "প্রারম্ভিক", "purchase": "ক্রয়/প্রাপ্তি", "direct_in": "সরাসরি স্টক ইন", "recovered": "ফেরত/উদ্ধার",
    "direct_out": "সরাসরি স্টক আউট", "req_issue": "চাহিদাপত্রে ইস্যু", "transfer_in": "স্থানান্তর (প্রাপ্তি)",
    "transfer_out": "স্থানান্তর (প্রেরণ)", "damage": "ক্ষতি/বাতিল", "audit_in": "যাচাই (বাড়তি)", "audit_out": "যাচাই (ঘাটতি)",
    "adjust_in": "সমন্বয় (জমা)", "adjust_out": "সমন্বয় (বাদ)", "pool_in": "ক্যাটাগরি পরিবর্তন (জমা)", "pool_out": "ক্যাটাগরি পরিবর্তন (বাদ)",
    "other_in": "অন্যান্য জমা", "other_out": "অন্যান্য বাদ",
}  # fmt: skip
ISSUES = ("direct_out", "req_issue")


@dataclass
class Line:
    at: datetime
    day: date
    office: Office
    txn_number: str
    category: str
    ref: str
    party: str
    party_id: Any
    work: str
    voucher: str
    item_code: str
    item_name: str
    uom: str
    ft_in: bool
    pool: str
    grade: str
    qty: Decimal
    value: Decimal
    balance: Decimal
    reason: str = ""


def stores(user: User, organization: Organization, params: Params, perm: str = VIEW) -> list[Office]:
    offices = org_selectors.office_qs(user, organization, perm).filter(warehouse__isnull=False)
    if params.offices:
        offices = offices.filter(key__in=params.offices)
    return list(offices.order_by("key"))


def period(params: Params) -> tuple[date, date]:
    today = timezone.now().astimezone(DHAKA).date()
    return params.day_from or today.replace(day=1), params.day_to or today


def day_start(value: date, end: bool = False) -> datetime:
    return datetime.combine(value + timedelta(days=1 if end else 0), time.min, tzinfo=DHAKA)


def ledger(offices: list[Office], params: Params) -> Any:
    qs = inventory.store_ledger([o.warehouse_id for o in offices])
    if params.pool:
        qs = qs.filter(pool__code=params.pool.upper())
    if params.grade:
        qs = qs.filter(grade__code=params.grade.upper())
    if params.q.strip():
        t = params.q.strip()
        qs = qs.filter(Q(item__code__icontains=t) | Q(item__name_en__icontains=t) | Q(item__name_bn__icontains=t))
    return qs


def category(txn: Any, papers: _Papers, qty: Decimal) -> str:
    kind, doc = txn.txn_type, txn.source_doc_id
    if kind == "OPENING":
        return "opening"
    if kind == "RECEIPT":
        r = papers.receipt.get(doc)
        if r is None:
            return "other_in"
        kinds: dict[str, str] = {ReceiptKind.RECOVERED.value: "recovered", ReceiptKind.DIRECT.value: "direct_in"}
        return kinds.get(r.kind, "purchase")
    if kind == "RETURN":
        return "recovered"
    if kind == "ISSUE":
        return "req_issue" if txn.pk in papers.requisition else ("direct_out" if doc in papers.issue else "other_out")
    if kind == "ADJUSTMENT" and doc in papers.writeoff:  # a damage write-off posts as an adjustment out of DAMAGED
        return "damage"
    pair = {
        "TRANSFER_DISPATCH": ("transfer_in", "transfer_out"), "TRANSFER_RECEIVE": ("transfer_in", "transfer_out"),
        "AUDIT_ADJUSTMENT": ("audit_in", "audit_out"), "ADJUSTMENT": ("adjust_in", "adjust_out"),
        "POOL_MOVE": ("pool_in", "pool_out"), "DISPOSAL": ("damage", "damage"),
    }.get(kind)  # fmt: skip
    if pair:
        return pair[0] if qty > 0 else pair[1]
    return "other_in" if qty > 0 else "other_out"


def _party(papers: _Papers, txn: Any, qty: Decimal) -> tuple[str, str, Any, str, str]:
    """(ref, party, party id, work, voucher) of one transaction."""
    entry = papers.describe(txn, abs(qty), qty < 0)
    party_id = None
    if txn.pk in papers.requisition:
        info = getattr(papers.requisition[txn.pk].requisition, "br_req", None)
        party_id = info.requester_employee_id if info is not None else None
    elif txn.source_doc_id in papers.issue:
        party_id = papers.issue[txn.source_doc_id].employee_id
    work = " · ".join(x for x in (entry.work, entry.remark) if x)
    return entry.ref, entry.party, party_id, work, entry.voucher


def lines(
    user: User,
    organization: Organization,
    params: Params,
    *,
    perm: str = VIEW,
    categories: tuple[str, ...] | None = None,
    start: date | None = None,
    end: date | None = None,
) -> list[Line]:
    """The month (or `from`..`to`) of the caller's stores as lines, oldest first."""
    first, last = (start, end) if start and end else period(params)
    offices = {o.warehouse_id: o for o in stores(user, organization, params, perm)}
    moves = list(
        ledger(list(offices.values()), params)
        .filter(counts_on__gte=first, counts_on__lte=last)
        .select_related("txn", "item__base_uom", "pool", "grade")
        .order_by("counts_on", "posted_at", "txn__number", "item__code")
    )
    papers = _Papers([m.txn for m in moves])
    ft = set(masterdata_selectors.ft_in_unit_codes(organization))
    groups: dict[tuple[Any, ...], list[Any]] = defaultdict(list)
    for m in moves:
        groups[(m.txn_id, m.warehouse_id, m.item_id, m.pool_id, m.grade_id)].append(m)
    out: list[Line] = []
    for group in groups.values():
        net = sum((m.qty_delta for m in group), ZERO)
        if net == 0:
            continue
        head, tail = group[0], group[-1]
        kind = category(head.txn, papers, net)
        if categories is not None and kind not in categories:
            continue
        ref, party, party_id, work, voucher = _party(papers, head.txn, net)
        out.append(
            Line(
                at=head.posted_at, day=head.counts_on, office=offices[head.warehouse_id], txn_number=head.txn.number,
                category=kind, ref=ref, party=party, party_id=party_id, work=work, voucher=voucher, item_code=head.item.code,
                item_name=head.item.name_bn or head.item.name_en, uom=head.item.base_uom.code, ft_in=head.item.base_uom.code in ft,
                pool=head.pool.code, grade=head.grade.code, qty=net, value=sum((m.value_delta for m in group), ZERO),
                balance=tail.balance_after, reason=head.txn.reason_code,
            )
        )  # fmt: skip
    return _running(out, offices, first, params)


def _running(out: list[Line], offices: dict[Any, Office], first: date, params: Params) -> list[Line]:
    """The balance after each line, per office + item + pool + grade (core's `balance_after` is the balance of one
    location/status/lot row, which is not what a store keeper reads): what was there before the period plus the lines
    so far."""
    before: dict[tuple[str, str, str, str], Decimal] = defaultdict(lambda: ZERO)
    held = inventory.balances_on(ledger(list(offices.values()), params), first - timedelta(days=1))
    items = dict(Item.objects.filter(pk__in={k[1] for k in held}).values_list("pk", "code"))
    pools, grades = dict(StockPool.objects.values_list("pk", "code")), dict(
        StockGrade.objects.values_list("pk", "code")
    )
    for (warehouse, item, pool, grade), qty in held.items():
        before[(offices[warehouse].key, items[item], pools[pool], grades[grade])] += qty
    for ln in out:
        key = (ln.office.key, ln.item_code, ln.pool, ln.grade)
        before[key] += ln.qty
        ln.balance = before[key]
    return out
