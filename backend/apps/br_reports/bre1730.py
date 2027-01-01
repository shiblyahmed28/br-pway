"""br_reports: the data of the B.R.E/1730 monthly return of one store (6.2), built only from the core ledger.

Sections (one per category, in the order of the form) -> rows (item x grade, by item code) -> receipts[] and issues[].
A row is `opening + receipts - issues = closing`, where opening is the stock before the month, and the entries are the
month's movements of the store grouped by document. Stock in transit and plain status changes are not store stock: they
are left out (a transfer is an issue at the sender when it leaves and a receipt at the receiver when it arrives)."""

from __future__ import annotations

import calendar
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from apps.br_items import selectors as item_selectors
from apps.br_items.services import POOLS
from apps.br_org.models import Office
from apps.br_org.rules import setting
from apps.br_store.models import BrDamage, BrIssueInfo, BrReceiptInfo, BrReqIssue, PoolTransfer
from apps.br_store.selectors_status import names as people_names
from apps.br_store.services_dates import late_remark
from apps.br_transfer.models import TransferOrderInfo
from apps.inventory import selectors as inventory
from apps.inventory.models import StockGrade, StockPool
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Item

from .labels import bn as bn_label
from .models import EDITABLE, SENT, MonthlyReturn

DHAKA = ZoneInfo("Asia/Dhaka")
ZERO = Decimal("0")
SCALE = {"NEW": "br.sanction.new", "SH": "br.sanction.sh", "US": "br.sanction.us"}  # condition -> its setting
TYPE_BN = {
    "OPENING": "প্রারম্ভিক মজুদ", "RECEIPT": "প্রাপ্তি", "ISSUE": "ইস্যু", "RETURN": "ফেরত", "ADJUSTMENT": "সমন্বয়",
    "AUDIT_ADJUSTMENT": "মজুদ যাচাইয়ের সমন্বয়", "DISPOSAL": "বাতিল", "POOL_MOVE": "ক্যাটাগরি পরিবর্তন",
    "REVERSAL": "বাতিলকরণ", "TRANSFER_DISPATCH": "স্থানান্তর", "TRANSFER_RECEIVE": "স্থানান্তর (প্রাপ্তি)",
}  # fmt: skip


@dataclass
class Entry:
    ref: str
    party: str
    work: str
    voucher: str
    qty: Decimal
    voucher_bn: str = "চালান"  # what the voucher is
    remark: str = ""


@dataclass
class Row:
    key: tuple[Any, Any, Any]  # item, pool, grade
    item_code: str
    item_name_bn: str
    unit: str
    ft_in: bool
    grade: str
    grade_name_bn: str
    sanction: Decimal | None
    opening: Decimal = ZERO
    receipts: list[Entry] = field(default_factory=list)
    issues: list[Entry] = field(default_factory=list)

    @property
    def received(self) -> Decimal:
        return sum((e.qty for e in self.receipts), ZERO)

    @property
    def total(self) -> Decimal:
        return self.opening + self.received

    @property
    def issued(self) -> Decimal:
        return sum((e.qty for e in self.issues), ZERO)

    @property
    def closing(self) -> Decimal:
        return self.total - self.issued


@dataclass
class Section:
    pool_code: str
    pool_name_bn: str
    rows: list[Row] = field(default_factory=list)


@dataclass
class Return:
    office: Office
    start: date
    end: date
    sections: list[Section]  # the categories with stock or movement
    memo_no: str = ""  # the memo number, once the month is submitted
    checked_by: str = ""  # in Bangla; empty while that step is open
    submitted_by: str = ""
    pools: list[tuple[str, str]] = field(default_factory=list)  # code and Bangla name, in the order of the form

    @property
    def form(self) -> list[Section]:
        """What the paper has: all five categories, also one with nothing in it."""
        filled = {s.pool_code: s for s in self.sections}
        five = [filled.pop(code) if code in filled else Section(code, name) for code, name in self.pools]
        return five + list(filled.values())


def month_bounds(year: int, month: int) -> tuple[datetime, datetime, date, date]:
    """The month as Dhaka-midnight datetimes `[start, next start)` and its first and last day."""
    first, last = date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
    return (
        datetime.combine(first, time.min, tzinfo=DHAKA),
        datetime.combine(last + timedelta(days=1), time.min, tzinfo=DHAKA),
        first,
        last,
    )


def _store_movements(office: Office) -> Any:
    """The ledger of the store's own stock: not what is on the road, not plain status changes."""
    assert office.warehouse_id is not None
    return inventory.store_ledger([office.warehouse_id])


# ---------------------------------------------------------------- who, to whom, for what work, voucher
class _Papers:
    """Looks up the BR paper behind each transaction, once, for every transaction of the month."""

    def __init__(self, txns: list[Any]) -> None:
        docs = {t.source_doc_id for t in txns if t.source_doc_id}
        txn_ids = {t.pk for t in txns}
        self.issue = {
            x.document_id: x
            for x in BrIssueInfo.objects.filter(document_id__in=docs).select_related("employee", "gang", "work_type")
        }
        self.receipt = {
            x.document_id: x for x in BrReceiptInfo.objects.filter(document_id__in=docs).select_related("source_batch")
        }
        self.transfer = {
            x.transfer_id: x
            for x in TransferOrderInfo.objects.filter(transfer_id__in=docs).select_related("source", "destination")
        }
        self.writeoff = set(BrDamage.objects.filter(writeoff_id__in=docs).values_list("writeoff_id", flat=True))
        self.move = {x.document_id: x for x in PoolTransfer.objects.filter(document_id__in=docs)}
        self.requisition = {
            x.issue.transaction_id: x
            for x in BrReqIssue.objects.filter(issue__transaction_id__in=txn_ids).select_related(
                "requisition__br_req__work_type", "requisition__br_req__gang", "requisition__br_req__requester_employee"
            )
        }

    def describe(self, txn: Any, qty: Decimal, outgoing: bool) -> Entry:
        """Who, for what work, voucher; with the remark of a late entry that counts in a later month."""
        entry = self._describe(txn, qty, outgoing)
        entry.remark = late_remark(txn.real_date, txn.counts_on)["bn"]
        return entry

    def _describe(self, txn: Any, qty: Decimal, outgoing: bool) -> Entry:
        number, doc = txn.number, txn.source_doc_id
        if txn.pk in self.requisition:
            made = self.requisition[txn.pk]
            req = made.requisition
            info = getattr(req, "br_req", None)
            who = ""
            if info is not None:
                who = (info.requester_employee.name_bn if info.requester_employee else "") or (
                    f"গ্যাং {info.gang.number}" if info.gang else ""
                )
            work = info.work_type.name_bn if info is not None and info.work_type else ""
            return Entry(number, who, work, made.challan_no, qty)
        if doc in self.issue:
            x = self.issue[doc]
            who = x.employee.name_bn if x.employee else (f"গ্যাং {x.gang.number}" if x.gang else "")
            return Entry(number, who, x.work_desc_bn or x.work_type.name_bn, x.challan_no, qty)
        if doc in self.receipt:
            r = self.receipt[doc]
            whom = r.from_whom or (r.source_batch.title_bn if r.source_batch else "")
            ref = r.pr_ref or (r.source_batch.reference_no if r.source_batch else "") or number
            return Entry(ref, whom, bn_label(r.kind, r.get_kind_display()), r.voucher_no, qty, "ভাউচার")
        if doc in self.transfer:
            t = self.transfer[doc]
            other = t.destination if outgoing else t.source
            word = "স্থানান্তর" if outgoing else "স্থানান্তর (প্রাপ্তি)"
            return Entry(number, other.name_bn, word, t.challan_no, qty)
        if doc in self.move:
            m = self.move[doc]
            return Entry(number, "", m.reason_bn, m.challan_no, qty)
        return Entry(number, "", txn.remarks[:80] or TYPE_BN.get(txn.txn_type, txn.txn_type), "", qty)


def signers(ret: MonthlyReturn) -> tuple[uuid.UUID | None, uuid.UUID | None]:
    """Who checked and who sent the return as it stands now; None while that step is open (again)."""
    checked = None if ret.status in EDITABLE else ret.checked_by_id
    return checked, ret.submitted_by_id if ret.status in SENT else None


def build_return(office: Office, year: int, month: int) -> Return:
    """The return of `office` for the month. Raises ValueError for a store with no warehouse."""
    if office.warehouse_id is None:
        raise ValueError("This office is not a store.")
    _start, _end, first, last = month_bounds(year, month)
    ledger = _store_movements(office)
    ft_in = set(masterdata_selectors.ft_in_unit_codes(office.organization))
    before = inventory.balances_on(ledger, first - timedelta(days=1))
    opening: dict[Any, Decimal] = {key[1:]: qty for key, qty in before.items()}
    moves = list(
        ledger.filter(counts_on__gte=first, counts_on__lte=last)
        .select_related("txn", "item__base_uom", "pool", "grade")
        .order_by("counts_on", "posted_at", "txn__number")
    )
    # D-BR-077: a document reversed in its own month is left out with its reversal (they cancel to nothing). A reversal
    # of an earlier month's document stays: that return is already sent, and this month's balance needs the entry.
    in_month = {m.txn_id for m in moves}
    undone = {m.txn_id for m in moves if m.txn.reverses_id in in_month}
    undone |= {m.txn.reverses_id for m in moves if m.txn_id in undone}
    moves = [m for m in moves if m.txn_id not in undone]
    papers = _Papers([m.txn for m in moves])
    held = {key[0] for key in opening} | {m.item_id for m in moves}
    own_scale = item_selectors.scale_lookup(held, {office.pk})
    by_grade = {grade: Decimal(setting(key, office)) for grade, key in SCALE.items()}
    rows: dict[tuple[Any, Any, Any], Row] = {}
    names: dict[Any, tuple[str, str]] = {}

    def row_for(item: Any, pool: Any, grade: Any) -> Row:
        key = (item.pk, pool.pk, grade.pk)
        if key not in rows:
            scale = own_scale(item.pk, office.pk)  # what the Admin set for the item, else by its condition
            rows[key] = Row(
                key=key, item_code=item.code, item_name_bn=item.name_bn or item.name_en, unit=item.base_uom.code,
                ft_in=item.base_uom.code in ft_in, grade=grade.code, grade_name_bn=grade.name_bn or grade.code,
                sanction=by_grade.get(grade.code) if scale is None else scale, opening=opening.get(key, ZERO),
            )  # fmt: skip
            names[pool.pk] = (pool.code, pool.name_bn or pool.code)
        return rows[key]

    grouped: dict[tuple[Any, Any, Any, Any], list[Any]] = defaultdict(list)
    for m in moves:
        grouped[(m.txn_id, m.item_id, m.pool_id, m.grade_id)].append(m)
    for (_txn, _item, _pool, _grade), movements in grouped.items():
        net = sum((m.qty_delta for m in movements), ZERO)
        if net == 0:
            continue
        first_move = movements[0]
        row = row_for(first_move.item, first_move.pool, first_move.grade)
        entry = papers.describe(first_move.txn, abs(net), net < 0)
        (row.receipts if net > 0 else row.issues).append(entry)
    # stock held at the start with no movement in the month still has a row
    quiet = [k for k, q in opening.items() if q != 0 and k not in rows]
    if quiet:
        items = {i.pk: i for i in Item.objects.filter(pk__in={k[0] for k in quiet}).select_related("base_uom")}
        pools = {p.pk: p for p in StockPool.objects.filter(pk__in={k[1] for k in quiet})}
        grades = {g.pk: g for g in StockGrade.objects.filter(pk__in={k[2] for k in quiet})}
        for item_id, pool_id, grade_id in quiet:
            row_for(items[item_id], pools[pool_id], grades[grade_id])
    sections: dict[Any, Section] = {}
    for (_item, pool_id, _grade), row in rows.items():
        sections.setdefault(pool_id, Section(*names[pool_id])).rows.append(row)
    place = {code: n for n, (code, *_) in enumerate(POOLS)}
    ordered = sorted(sections.values(), key=lambda s: (place.get(s.pool_code, len(place)), s.pool_code))
    for section in ordered:
        section.rows.sort(key=lambda r: (r.item_code, r.grade))
    called = dict(StockPool.objects.filter(organization=office.organization).values_list("code", "name_bn"))
    categories = [(code, called.get(code) or name) for code, _en, name, *_ in POOLS]
    ret = Return(office=office, start=first, end=last, sections=ordered, pools=categories)
    stored = MonthlyReturn.objects.filter(office=office, year=year, month=month).first()
    if stored is not None:
        ret.memo_no = stored.memo_no
        done = signers(stored)
        people = people_names({pk for pk in done if pk})
        ret.checked_by, ret.submitted_by = (people[pk]["by_bn"] if pk in people else "" for pk in done)
    return ret
