# ruff: noqa: E501
"""br_reports: the transaction, issue, requisition, ledger and consumption groups of the report catalogue (6.5).
Ledger-based reports read `ledger.lines`; document-based ones (requisitions, transfers, damage, counts) read their own
BR records through the offices the caller reaches with `br.reports.view`. Nothing here writes."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import Q

from apps.br_org.models import Employee, Office
from apps.br_store.models import AuditLine, BrDamage, BrIssueInfo, BrReqInfo
from apps.br_store.services_in import recovery_state
from apps.br_transfer.models import TransferOrderLine
from apps.inventory import selectors as inventory
from core.accounts.models import User
from core.organizations.models import Organization

from . import labels, ledger
from .catalogue import Column, Params, Report, Table, register
from .reports_stock import one_unit_totals, stock_register

ZERO = Decimal("0")
C = Column
OFFICE = C("office_name_bn", "অফিস", "Store")
ITEM = [
    C("item_code", "কোড", "Code"),
    C("item_name", "আইটেম", "Item"),
    C("pool", "ক্যাটাগরি", "Category"),
    C("grade", "অবস্থা", "Condition"),
]
LINE_FILTERS = ("office", "pool", "grade", "q", "from", "to")


def _sum(rows: list[dict[str, Any]], *keys: str) -> dict[str, Decimal]:
    return {k: sum((Decimal(r[k]) for r in rows), ZERO) for k in keys}


def _row(ln: ledger.Line, **more: Any) -> dict[str, Any]:
    """One ledger line as a table row. `qty` is unsigned here; `signed` keeps the direction."""
    return {
        "at": ln.at.isoformat(), "day": ln.day.isoformat(), "office_name_bn": ln.office.name_bn, "office": ln.office.key, "txn": ln.txn_number,
        "kind": ledger.CATEGORY_BN[ln.category], "category": ln.category, "ref": ln.ref, "party": ln.party, "party_id": ln.party_id,
        "work": ln.work, "voucher": ln.voucher, "item_code": ln.item_code, "item_name": ln.item_name, "pool": ln.pool,
        "grade": ln.grade, "ft_in": ln.ft_in, "qty": abs(ln.qty), "signed": ln.qty, "value": abs(ln.value),
        "in_qty": ln.qty if ln.qty > 0 else None, "out_qty": -ln.qty if ln.qty < 0 else None, "balance": ln.balance,
        "reason": ln.reason, **more,
    }  # fmt: skip


def _table(
    bn: str, en: str, cols: list[Column], rows: list[dict[str, Any]], totals: tuple[str, ...] = (), note: str = ""
) -> Table:
    _feet_and_inches(rows)
    totals = one_unit_totals(cols, rows, totals)
    return Table(bn, en, cols, rows, _sum(rows, *totals) if totals else {}, note)


def _feet_and_inches(rows: list[dict[str, Any]]) -> None:
    """Rows that did not know their unit are marked here: an item whose unit is written as feet and inches (rails)
    must print as feet and inches in every report."""
    from apps.masterdata.models import Item

    codes = {r["item_code"] for r in rows if r.get("item_code") and r.get("ft_in") is False}
    if codes:
        ft = set(Item.objects.filter(code__in=codes, base_uom__display_format="ft-in").values_list("code", flat=True))
        for r in rows:
            if r.get("item_code") in ft:
                r["ft_in"] = True


def _note(params: Params) -> str:
    a, b = ledger.period(params)
    return f"{a.isoformat()} — {b.isoformat()}"


def _by(
    rows: list[dict[str, Any]], keys: tuple[str, ...], sums: tuple[str, ...], *, documents: bool = False
) -> list[dict[str, Any]]:
    """Group rows by `keys`, adding up `sums` and counting the rows in `n`. With `documents`, `n` counts challans
    (a three-item challan is one), a row with no voucher counting as its own document."""
    groups: dict[tuple[Any, ...], dict[str, Any]] = {}
    seen: dict[tuple[Any, ...], set[Any]] = {}
    for r in rows:
        k = tuple(r[k] for k in keys)
        g = groups.setdefault(k, {**{k: r[k] for k in keys}, "ft_in": r["ft_in"], "n": 0, **dict.fromkeys(sums, ZERO)})
        if documents:
            seen.setdefault(k, set()).add(r["voucher"] or r["txn"])
            g["n"] = len(seen[k])
        else:
            g["n"] += 1
        for s in sums:
            g[s] += r[s]
    return sorted(groups.values(), key=lambda g: tuple(str(g[k]) for k in keys))


# ---------------------------------------------------------------- receipts and issues
def _flow(cats: tuple[str, ...], party_bn: str, party_en: str):
    def run(user: User, organization: Organization, params: Params) -> Table:
        rows = [_row(x) for x in ledger.lines(user, organization, params, categories=cats)]
        cols = [
            C("day", "তারিখ", "Date", "date"),
            OFFICE,
            C("txn", "নং", "No"),
            C("ref", "সূত্র", "Reference"),
            C("party", party_bn, party_en),
            C("work", "কোন কাজে/ধরন", "Work / kind"),
            C("voucher", "ভাউচার/চালান", "Voucher"),
            *ITEM,
            C("qty", "পরিমাণ", "Qty", "qty"),
            C("value", "মূল্য (৳)", "Value", "money"),
        ]
        return _table("", "", cols, rows, ("value",), _note(params))

    return run


def _titled(run: Any, bn: str, en: str) -> Any:
    def go(user: User, organization: Organization, params: Params) -> Table:
        t = run(user, organization, params)
        t.title_bn, t.title_en = bn, en
        return t

    return go


def stock_out_by_employee(user: User, organization: Organization, params: Params) -> Table:
    rows = _by(
        [_row(x) for x in ledger.lines(user, organization, params, categories=ledger.ISSUES)],
        ("office_name_bn", "party_id", "party"),  # by person, so two people with one name stay apart
        ("value",),
        documents=True,
    )
    cols = [
        OFFICE,
        C("party", "গ্রহীতা (কর্মচারী/গ্যাং)", "Employee / gang"),
        C("n", "ইস্যুর সংখ্যা", "Issues", "int"),
        C("value", "মূল্য (৳)", "Value", "money"),
    ]
    return _table("কর্মচারী অনুযায়ী স্টক আউট", "Stock out by employee", cols, rows, ("n", "value"), _note(params))


def my_issued_items(user: User, organization: Organization, params: Params) -> Table:
    me = Employee.objects.filter(organization=organization, user=user).first()
    rows = [
        _row(x)
        for x in ledger.lines(user, organization, params, categories=ledger.ISSUES)
        if me is not None and x.party_id == me.pk
    ]
    cols = [
        C("day", "তারিখ", "Date", "date"),
        C("voucher", "চালান", "Challan"),
        C("work", "কোন কাজে", "Work"),
        *ITEM,
        C("qty", "পরিমাণ", "Qty", "qty"),
    ]
    return _table("আমার ইস্যুকৃত মালামাল", "My issued items", cols, rows, (), _note(params))


def item_issue_by_item(user: User, organization: Organization, params: Params) -> Table:
    rows = _by(
        [_row(x) for x in ledger.lines(user, organization, params, categories=ledger.ISSUES)],
        ("office_name_bn", "item_code", "item_name", "pool", "grade"),
        ("qty", "value"),
    )
    cols = [
        OFFICE,
        *ITEM,
        C("n", "ইস্যুর সংখ্যা", "Issues", "int"),
        C("qty", "পরিমাণ", "Qty", "qty"),
        C("value", "মূল্য (৳)", "Value", "money"),
    ]
    return _table("আইটেম অনুযায়ী ইস্যু", "Item issue by item", cols, rows, ("n", "value"), _note(params))


def item_issue_by_employee(user: User, organization: Organization, params: Params) -> Table:
    rows = _by(
        [_row(x) for x in ledger.lines(user, organization, params, categories=ledger.ISSUES)],
        ("office_name_bn", "party_id", "party", "item_code", "item_name", "pool", "grade"),
        ("qty", "value"),
    )
    cols = [
        OFFICE,
        C("party", "গ্রহীতা", "Receiver"),
        *ITEM,
        C("n", "ইস্যুর সংখ্যা", "Issues", "int"),
        C("qty", "পরিমাণ", "Qty", "qty"),
        C("value", "মূল্য (৳)", "Value", "money"),
    ]
    return _table("কর্মচারী অনুযায়ী আইটেম ইস্যু", "Item issue by employee", cols, rows, ("n", "value"), _note(params))


# ---------------------------------------------------------------- consumption
def consumption_all(user: User, organization: Organization, params: Params) -> Table:
    rows = []
    for ln in ledger.lines(user, organization, params, categories=(*ledger.ISSUES, "recovered", "damage")):
        rows.append(
            _row(
                ln,
                issued=abs(ln.qty) if ln.category in ledger.ISSUES else ZERO,
                back=ln.qty if ln.category == "recovered" else ZERO,
                damage=(
                    abs(ln.qty) if ln.category == "damage" else ZERO
                ),  # its own column, not consumption (D-BR-048 (12))
            )
        )
    grouped = _by(
        rows, ("office_name_bn", "item_code", "item_name", "pool", "grade"), ("issued", "back", "damage", "value")
    )
    for g in grouped:
        g["consumed"] = g["issued"] - g["back"]
    cols = [
        OFFICE,
        *ITEM,
        C("issued", "ইস্যু", "Issued", "qty"),
        C("back", "ফেরত/উদ্ধার", "Recovered", "qty"),
        C("consumed", "ব্যবহৃত", "Consumed", "qty"),
        C("damage", "ক্ষতি/বাতিল", "Damaged / written off", "qty"),
    ]
    return _table("ব্যবহার (সারাংশ)", "Consumption (all)", cols, grouped, (), _note(params))


consumption_detail = _titled(_flow(ledger.ISSUES, "গ্রহীতা", "Receiver"), "ব্যবহার (বিস্তারিত)", "Consumption (detail)")


# ---------------------------------------------------------------- ledgers
def stock_ledger(user: User, organization: Organization, params: Params) -> Table:
    rows = sorted(
        (_row(x) for x in ledger.lines(user, organization, params)),
        key=lambda r: (r["office"], r["item_code"], r["pool"], r["grade"], r["at"], r["txn"]),
    )
    cols = [
        OFFICE,
        *ITEM,
        C("day", "তারিখ", "Date", "date"),
        C("txn", "নং", "No"),
        C("kind", "ধরন", "Kind"),
        C("in_qty", "জমা", "In", "qty"),
        C("out_qty", "বাদ", "Out", "qty"),
        C("balance", "জের", "Balance", "qty"),
    ]
    return _table("স্টক লেজার", "Stock ledger", cols, rows, (), _note(params))


def ledger_detail(user: User, organization: Organization, params: Params) -> Table:
    rows = [_row(x) for x in ledger.lines(user, organization, params)]
    cols = [
        C("day", "তারিখ", "Date", "date"),
        OFFICE,
        C("txn", "নং", "No"),
        C("kind", "ধরন", "Kind"),
        C("ref", "সূত্র", "Reference"),
        C("party", "কার সাথে", "Party"),
        C("work", "কোন কাজে", "Work"),
        C("voucher", "ভাউচার", "Voucher"),
        *ITEM,
        C("in_qty", "জমা", "In", "qty"),
        C("out_qty", "বাদ", "Out", "qty"),
        C("value", "মূল্য (৳)", "Value", "money"),
        C("balance", "জের", "Balance", "qty"),
    ]
    return _table("লেজার (বিস্তারিত)", "Ledger detail", cols, rows, ("value",), _note(params))


SUMMARY = (
    ("purchase", "ক্রয়", "Purchase", ("purchase",)), ("audit_in", "যাচাই (বাড়তি)", "Audit in", ("audit_in",)),
    ("issue_return", "ইস্যু ফেরত", "Issue return", ("recovered",)), ("direct_in", "সরাসরি ইন", "Direct in", ("direct_in",)),
    ("grant", "অন্যান্য জমা", "Other in", ("adjust_in", "other_in", "pool_in")), ("transfer_in", "স্থানান্তর ইন", "Transfer in", ("transfer_in",)),
    ("issue", "ইস্যু", "Issue", ("req_issue",)), ("transfer_out", "স্থানান্তর আউট", "Transfer out", ("transfer_out",)),
    ("damage", "ক্ষতি", "Damage", ("damage",)), ("audit_out", "যাচাই (ঘাটতি)", "Audit out", ("audit_out",)),
    ("direct_out", "সরাসরি আউট", "Direct out", ("direct_out",)), ("other_out", "অন্যান্য বাদ", "Other out", ("adjust_out", "other_out", "pool_out")),
)  # fmt: skip


def ledger_summary(user: User, organization: Organization, params: Params) -> Table:
    first, last = ledger.period(params)
    offices = ledger.stores(user, organization, params)
    before: dict[tuple[Any, ...], Decimal] = defaultdict(lambda: ZERO)
    before.update(inventory.balances_on(ledger.ledger(offices, params), first - timedelta(days=1)))
    rows: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    by_cat = {c: name for name, _bn, _en, cats in SUMMARY for c in cats}
    for ln in ledger.lines(user, organization, params):
        row = rows.setdefault((ln.office.key, ln.item_code, ln.pool, ln.grade), {"office_name_bn": ln.office.name_bn, "office": ln.office.key, "item_code": ln.item_code, "item_name": ln.item_name, "pool": ln.pool, "grade": ln.grade, "ft_in": ln.ft_in, "opening": ZERO, **{n: ZERO for n, *_ in SUMMARY}})  # fmt: skip
        if ln.category == "opening":
            row["opening"] += ln.qty
        elif ln.category in by_cat:
            row[by_cat[ln.category]] += abs(ln.qty)
    # stock held before the period but untouched in it
    from apps.inventory.models import StockGrade, StockPool
    from apps.masterdata.models import Item

    wh = {o.warehouse_id: o for o in offices}
    quiet = [k for k, q in before.items() if q != 0]
    items = {i.pk: i for i in Item.objects.filter(pk__in={k[1] for k in quiet}).select_related("base_uom")}
    pools = {p.pk: p for p in StockPool.objects.filter(pk__in={k[2] for k in quiet})}
    grades = {g.pk: g for g in StockGrade.objects.filter(pk__in={k[3] for k in quiet})}
    from apps.masterdata import selectors as masterdata_selectors

    ft = set(masterdata_selectors.ft_in_unit_codes(organization))
    for (w, i, p, g), q in before.items():
        if q == 0:
            continue
        office, item = wh[w], items[i]
        key = (office.key, item.code, pools[p].code, grades[g].code)
        row = rows.setdefault(key, {"office_name_bn": office.name_bn, "office": office.key, "item_code": item.code, "item_name": item.name_bn or item.name_en, "pool": key[2], "grade": key[3], "ft_in": item.base_uom.code in ft, "opening": ZERO, **{n: ZERO for n, *_ in SUMMARY}})  # fmt: skip
        row["opening"] += q
    incoming = ("purchase", "audit_in", "issue_return", "direct_in", "grant", "transfer_in")
    out = sorted(rows.values(), key=lambda r: (r["office"], r["item_code"], r["pool"], r["grade"]))
    for r in out:
        r["closing"] = (
            r["opening"]
            + sum((r[n] for n in incoming), ZERO)
            - sum((r[n] for n, *_ in SUMMARY if n not in incoming), ZERO)
        )
    cols = [
        OFFICE,
        *ITEM,
        C("opening", "প্রারম্ভিক", "Opening", "qty"),
        *[C(n, bn, en, "qty") for n, bn, en, _ in SUMMARY],
        C("closing", "সমাপনী", "Closing", "qty"),
    ]
    return Table(
        "লেজার সারাংশ",
        "Ledger summary",
        cols,
        out,
        _sum(out, *one_unit_totals(cols, out, ("opening", *[n for n, *_ in SUMMARY], "closing"))),
        f"{first.isoformat()} — {last.isoformat()}",
    )


# ---------------------------------------------------------------- adjustments, damage, counts
def stock_adjustment(user: User, organization: Organization, params: Params) -> Table:
    rows = [
        _row(x)
        for x in ledger.lines(
            user, organization, params, categories=("audit_in", "audit_out", "adjust_in", "adjust_out")
        )
    ]
    cols = [
        C("day", "তারিখ", "Date", "date"),
        OFFICE,
        C("txn", "নং", "No"),
        C("kind", "ধরন", "Kind"),
        C("reason", "কারণ কোড", "Reason"),
        *ITEM,
        C("in_qty", "জমা", "In", "qty"),
        C("out_qty", "বাদ", "Out", "qty"),
        C("value", "মূল্য (৳)", "Value", "money"),
    ]
    return _table("স্টক সমন্বয়", "Stock adjustment", cols, rows, ("value",), _note(params))


def _offices_keyed(user: User, organization: Organization, params: Params) -> dict[Any, Office]:
    return {o.pk: o for o in ledger.stores(user, organization, params)}


def _within(qs: Any, field: str, params: Params) -> Any:
    first, last = ledger.period(params) if (params.day_from or params.day_to) else (None, None)
    if first:
        qs = qs.filter(**{f"{field}__date__gte": first, f"{field}__date__lte": last})
    return qs


def damage_writeoff(user: User, organization: Organization, params: Params) -> Table:
    offices = _offices_keyed(user, organization, params)
    rows = []
    for d in (
        _within(BrDamage.objects.filter(organization=organization, office_id__in=list(offices)), "created_at", params)
        .select_related("document")
        .order_by("office__key", "created_at")
    ):
        for ln in d.document.lines.select_related("item__base_uom").order_by("line_no"):
            rows.append({"day": d.created_at.astimezone(ledger.DHAKA).date().isoformat(), "office_name_bn": offices[d.office_id].name_bn, "office": offices[d.office_id].key, "no": d.document.number, "item_code": ln.item.code, "item_name": ln.item.name_bn or ln.item.name_en, "qty": ln.qty, "ft_in": False, "reason": d.reason_bn, "stage": labels.bn(d.stage, d.get_stage_display())})  # fmt: skip
    cols = [
        C("day", "তারিখ", "Date", "date"),
        OFFICE,
        C("no", "নং", "No"),
        C("item_code", "কোড", "Code"),
        C("item_name", "আইটেম", "Item"),
        C("qty", "পরিমাণ", "Qty", "qty"),
        C("reason", "কারণ", "Reason"),
        C("stage", "অবস্থা", "State"),
    ]
    return _table(
        "ক্ষতিগ্রস্ত মাল বাদ",
        "Damage write-off",
        cols,
        rows,
        (),
        _note(params) if (params.day_from or params.day_to) else "",
    )


def physical_stock_entry(user: User, organization: Organization, params: Params) -> Table:
    offices = _offices_keyed(user, organization, params)
    lines = (
        AuditLine.objects.filter(organization=organization, sheet__office_id__in=list(offices))
        .select_related("sheet", "item", "pool", "grade")
        .order_by("sheet__office__key", "sheet__ref_no", "item__code")
    )
    lines = (
        _within(lines, "sheet__started_at", Params(day_from=params.day_from, day_to=params.day_to))
        if (params.day_from or params.day_to)
        else lines
    )
    if params.pool:
        lines = lines.filter(pool__code=params.pool.upper())
    rows = []
    for ln in lines:
        counted = ln.counted_qty
        rows.append({"office_name_bn": offices[ln.sheet.office_id].name_bn, "sheet": ln.sheet.ref_no, "stage": labels.bn(ln.sheet.stage, ln.sheet.get_stage_display()), "item_code": ln.item.code, "item_name": ln.item.name_bn or ln.item.name_en, "pool": ln.pool.code, "grade": ln.grade.code, "system": ln.system_qty, "counted": counted, "diff": None if counted is None else counted - ln.system_qty, "reason": ln.reason_bn, "ft_in": False})  # fmt: skip
    cols = [
        OFFICE,
        C("sheet", "শীট", "Sheet"),
        C("stage", "অবস্থা", "State"),
        *ITEM,
        C("system", "সিস্টেম", "System", "qty"),
        C("counted", "গণনা", "Counted", "qty"),
        C("diff", "পার্থক্য", "Difference", "qty"),
        C("reason", "কারণ", "Reason"),
    ]
    return _table("প্রকৃত মজুদ গণনা", "Physical stock entry", cols, rows, (), "")


# ---------------------------------------------------------------- returns and transfers
def return_recovered(user: User, organization: Organization, params: Params) -> Table:
    offices = _offices_keyed(user, organization, params)
    issues = (
        BrIssueInfo.objects.filter(
            organization=organization, office_id__in=list(offices), expects_recovery=True, stage="POSTED"
        )
        .select_related("employee", "gang", "document")
        .order_by("office__key", "challan_no")
    )
    issues = _within(issues, "created_at", params)
    rows = []
    for i in issues:
        state = recovery_state(i) or {}
        expected = state["issued"] if state["expected"] is None else state["expected"]  # as the page of returns
        who = i.employee.name_bn if i.employee else (f"গ্যাং {i.gang.number}" if i.gang else "")
        rows.append({"office_name_bn": offices[i.office_id].name_bn, "challan": i.challan_no, "party": who, "work": i.work_desc_bn, "expected": expected, "unused": state["unused"], "sh": state["sh"], "us": state["us"], "open": state["open"], "closed": "হ্যাঁ" if i.recovery_closed_at else "না", "ft_in": False})  # fmt: skip
    cols = [
        OFFICE,
        C("challan", "চালান", "Challan"),
        C("party", "গ্রহীতা", "Receiver"),
        C("work", "কোন কাজে", "Work"),
        C("expected", "প্রত্যাশিত", "Expected", "qty"),
        C("unused", "অব্যবহৃত ফেরত", "Unused", "qty"),
        C("sh", "এস/এইচ", "S/H", "qty"),
        C("us", "ইউ/এস", "U/S", "qty"),
        C("open", "বাকি", "Still out", "qty"),
        C("closed", "বন্ধ", "Closed"),
    ]
    return _table("ফেরত ও উদ্ধার", "Return and recovered", cols, rows, ("expected", "unused", "sh", "us", "open"), "")


def transfer_report(user: User, organization: Organization, params: Params) -> Table:
    reach = {o.pk: o for o in ledger.stores(user, organization, Params())}
    orders = (
        TransferOrderLine.objects.filter(organization=organization)
        .filter(Q(order__source_id__in=list(reach)) | Q(order__destination_id__in=list(reach)))
        .select_related("order__source", "order__destination", "item", "pool", "grade")
        .order_by("-order__created_at", "line_no")
    )
    if params.offices:
        orders = orders.filter(Q(order__source__key__in=params.offices) | Q(order__destination__key__in=params.offices))
    orders = _within(orders, "order__created_at", params)
    if params.stage:
        orders = orders.filter(order__stage=params.stage)
    if params.pool:
        orders = orders.filter(pool__code=params.pool.upper())
    if params.grade:
        orders = orders.filter(grade__code=params.grade.upper())
    if params.q.strip():
        orders = orders.filter(Q(item__code__icontains=params.q.strip()) | Q(item__name_bn__icontains=params.q.strip()))
    rows = [{"day": o.order.created_at.astimezone(ledger.DHAKA).date().isoformat(), "challan": o.order.challan_no, "source": o.order.source.name_bn, "destination": o.order.destination.name_bn, "item_code": o.item.code, "item_name": o.item.name_bn or o.item.name_en, "pool": o.pool.code, "grade": o.grade.code, "qty": o.qty, "received": o.qty_received, "shortage": o.qty_short, "damaged": o.qty_damaged, "stage": labels.bn(o.order.stage, o.order.get_stage_display()), "ft_in": False} for o in orders]  # fmt: skip
    cols = [
        C("day", "তারিখ", "Date", "date"),
        C("challan", "চালান", "Challan"),
        C("source", "প্রেরক", "From"),
        C("destination", "প্রাপক", "To"),
        *ITEM,
        C("qty", "আদেশ", "Ordered", "qty"),
        C("received", "গৃহীত", "Received", "qty"),
        C("shortage", "ঘাটতি", "Shortage", "qty"),
        C("damaged", "ক্ষতিগ্রস্ত", "Damaged", "qty"),
        C("stage", "অবস্থা", "State"),
    ]
    return _table("স্থানান্তর", "Transfer", cols, rows, (), _note(params) if (params.day_from or params.day_to) else "")


# ---------------------------------------------------------------- requisitions
def _reqs(user: User, organization: Organization, params: Params) -> Any:
    offices = _offices_keyed(user, organization, params)
    qs = (
        BrReqInfo.objects.filter(organization=organization, office_id__in=list(offices))
        .select_related("requisition", "office", "gang", "work_type", "requester_employee", "requisition__requester")
        .prefetch_related("requisition__lines")
        .order_by("office__key", "-requisition__created_at")
    )
    return _within(qs, "requisition__created_at", params)


def _who(i: BrReqInfo) -> str:
    return (
        i.requester_employee.name_bn
        if i.requester_employee
        else (i.requisition.requester.display_name or i.requisition.requester.username)
    )


def requisition_list(user: User, organization: Organization, params: Params) -> Table:
    rows = [{"day": i.requisition.created_at.astimezone(ledger.DHAKA).date().isoformat(), "office_name_bn": i.office.name_bn, "number": i.requisition.number, "who": _who(i), "gang": i.gang.number if i.gang else "", "work": i.work_type.name_bn if i.work_type else "", "state": labels.bn(i.requisition.state, i.requisition.get_state_display()), "lines": i.requisition.lines.count(), "ft_in": False} for i in _reqs(user, organization, params)]  # fmt: skip
    cols = [
        C("day", "তারিখ", "Date", "date"),
        OFFICE,
        C("number", "নং", "No"),
        C("who", "চাহিদাকারী", "Requester"),
        C("gang", "গ্যাং", "Gang"),
        C("work", "কাজের ধরন", "Work type"),
        C("lines", "লাইন", "Lines", "int"),
        C("state", "অবস্থা", "State"),
    ]
    return _table(
        "চাহিদাপত্রের তালিকা",
        "Requisition list",
        cols,
        rows,
        ("lines",),
        _note(params) if (params.day_from or params.day_to) else "",
    )


def requisition_by_employee(user: User, organization: Organization, params: Params) -> Table:
    groups: dict[tuple[str, str], dict[str, Any]] = {}
    for i in _reqs(user, organization, params):
        g = groups.setdefault(
            (i.office.name_bn, _who(i)),
            {
                "office_name_bn": i.office.name_bn,
                "who": _who(i),
                "total": 0,
                "done": 0,
                "open": 0,
                "closed": 0,
                "ft_in": False,
            },
        )
        g["total"] += 1
        state = i.requisition.state
        g[
            "done" if state == "COMPLETED" else "closed" if state in ("REJECTED", "CANCELLED", "EXPIRED") else "open"
        ] += 1
    rows = sorted(groups.values(), key=lambda r: (r["office_name_bn"], r["who"]))
    cols = [
        OFFICE,
        C("who", "চাহিদাকারী", "Requester"),
        C("total", "মোট", "Total", "int"),
        C("done", "সম্পন্ন", "Completed", "int"),
        C("open", "চলমান", "Open", "int"),
        C("closed", "বাতিল/প্রত্যাখ্যাত", "Closed", "int"),
    ]
    return _table(
        "চাহিদাকারী অনুযায়ী চাহিদাপত্র", "Requisition by employee", cols, rows, ("total", "done", "open", "closed"), ""
    )


def entitlement(user: User, organization: Organization, params: Params) -> Table:
    rows = []
    for i in _reqs(user, organization, params):
        for rule in (
            r for line in i.requisition.lines.all() for r in line.entitlement or []
        ):  # it is kept on each line
            rows.append({"office_name_bn": i.office.name_bn, "number": i.requisition.number, "who": _who(i), "rule": str(rule.get("rule", "")), "mode": str(rule.get("mode", "")), "allowed": Decimal(str(rule.get("allowed", 0))), "used": Decimal(str(rule.get("used", 0))), "asked": Decimal(str(rule.get("asked", 0))), "period": str(rule.get("period", "")), "ft_in": False})  # fmt: skip
    cols = [
        OFFICE,
        C("number", "চাহিদা নং", "Requisition"),
        C("who", "চাহিদাকারী", "Requester"),
        C("rule", "নিয়ম", "Rule"),
        C("mode", "ধরন", "Mode"),
        C("period", "সময়কাল", "Period"),
        C("allowed", "অনুমোদিত", "Allowed", "qty"),
        C("used", "ব্যবহৃত", "Used", "qty"),
        C("asked", "চাওয়া", "Asked", "qty"),
    ]
    return _table("এনটাইটেলমেন্ট", "Entitlement", cols, rows, (), "")


def monthly_inventory_stock(user: User, organization: Organization, params: Params) -> Table:
    """The register for one month (the whole of last month when no dates are given)."""
    if not (params.day_from or params.day_to):
        today = ledger.period(params)[1]
        end = today.replace(day=1)
        first = date(end.year - (end.month == 1), 12 if end.month == 1 else end.month - 1, 1)
        params = Params(
            offices=params.offices,
            pool=params.pool,
            grade=params.grade,
            q=params.q,
            day_from=first,
            day_to=end.fromordinal(end.toordinal() - 1),
        )
    t = stock_register(user, organization, params)
    t.title_bn, t.title_en = "মাসিক মজুদ", "Monthly inventory stock"
    return t


def register_all() -> None:
    P = "br.reports.view"
    stock = "br.stock.view"
    spec = (
        ("monthly_inventory_stock", "stock", "মাসিক মজুদ", "Monthly inventory stock", "মাসের শুরু, প্রাপ্তি, ইস্যু ও শেষ মজুদ", "The month's opening, receipts, issues and closing", (*LINE_FILTERS,), stock, monthly_inventory_stock),
        ("direct_stock_in", "transactions", "সরাসরি স্টক ইন", "Direct stock in", "সরাসরি গ্রহণ করা মাল", "Material received directly", LINE_FILTERS, P, _titled(_flow(("direct_in",), "কার কাছ থেকে", "From whom"), "সরাসরি স্টক ইন", "Direct stock in")),
        ("purchase_report", "transactions", "ক্রয় প্রতিবেদন", "Purchase report", "ক্রয়, প্রকল্প ও চুক্তির প্রাপ্তি", "Receipts against purchases, projects and contracts", LINE_FILTERS, P, _titled(_flow(("purchase",), "কার কাছ থেকে", "From whom"), "ক্রয় প্রতিবেদন", "Purchase report")),
        ("direct_stock_out", "transactions", "সরাসরি স্টক আউট", "Direct stock out", "ফোনে চাওয়া মালের ইস্যু", "Issues made on request", LINE_FILTERS, P, _titled(_flow(("direct_out",), "গ্রহীতা", "Receiver"), "সরাসরি স্টক আউট", "Direct stock out")),
        ("transfer_report", "transactions", "স্থানান্তর", "Transfer", "স্টোর থেকে স্টোরে স্থানান্তর", "Store to store transfers", LINE_FILTERS, P, transfer_report),
        ("return_recovered", "transactions", "ফেরত ও উদ্ধার", "Return and recovered", "ইস্যুর পর ফেরত আসা মাল", "Material that came back after an issue", ("office", "from", "to"), P, return_recovered),
        ("damage_writeoff", "forms", "ক্ষতিগ্রস্ত মাল বাদ", "Damage write-off", "ক্ষতির প্রতিবেদন ও বাতিলের অবস্থা", "Damage reports and where each write-off stands", ("office", "from", "to"), P, damage_writeoff),
        ("physical_stock_entry", "ledger", "প্রকৃত মজুদ গণনা", "Physical stock entry", "গণনার শীট ও পার্থক্য", "Count sheets and differences", ("office", "pool", "from", "to"), P, physical_stock_entry),
        ("stock_adjustment", "ledger", "স্টক সমন্বয়", "Stock adjustment", "গণনা ও সমন্বয়ে জমা-বাদ", "Counts and adjustments posted", LINE_FILTERS, P, stock_adjustment),
        ("stock_out_by_employee", "transactions", "কর্মচারী অনুযায়ী স্টক আউট", "Stock out by employee", "কে কতবার মাল নিয়েছেন", "How often each employee or gang took material", LINE_FILTERS, P, stock_out_by_employee),
        ("my_issued_items", "issues", "আমার ইস্যুকৃত মালামাল", "My issued items", "আপনার নামে ইস্যু হওয়া মাল", "Material issued in your name", ("from", "to"), P, my_issued_items),
        ("item_issue_by_item", "issues", "আইটেম অনুযায়ী ইস্যু", "Item issue by item", "প্রতিটি আইটেমের ইস্যু", "Issues of each item", LINE_FILTERS, P, item_issue_by_item),
        ("item_issue_by_employee", "issues", "কর্মচারী অনুযায়ী আইটেম ইস্যু", "Item issue by employee", "কে কোন আইটেম নিয়েছেন", "Which items each employee took", LINE_FILTERS, P, item_issue_by_employee),
        ("consumption_all", "ledger", "ব্যবহার (সারাংশ)", "Consumption (all)", "ইস্যু থেকে ফেরত বাদে ব্যবহৃত মাল", "Issued minus recovered, per item", LINE_FILTERS, P, consumption_all),
        ("consumption_detail", "ledger", "ব্যবহার (বিস্তারিত)", "Consumption (detail)", "প্রতিটি ইস্যুর বিস্তারিত", "Every issue in detail", LINE_FILTERS, P, consumption_detail),
        ("requisition_list", "issues", "চাহিদাপত্রের তালিকা", "Requisition list", "সব চাহিদাপত্র ও অবস্থা", "All requisitions and their state", ("office", "from", "to"), P, requisition_list),
        ("requisition_by_employee", "issues", "চাহিদাকারী অনুযায়ী চাহিদাপত্র", "Requisition by employee", "প্রতিজনের চাহিদাপত্র", "Requisitions per requester", ("office", "from", "to"), P, requisition_by_employee),
        ("entitlement", "issues", "এনটাইটেলমেন্ট", "Entitlement", "চাহিদার সময়ে এনটাইটেলমেন্টের হিসাব", "What the entitlement rules said at each request", ("office", "from", "to"), P, entitlement),
        ("stock_ledger", "ledger", "স্টক লেজার", "Stock ledger", "আইটেম অনুযায়ী জের সহ লেজার", "Per item ledger with the running balance", LINE_FILTERS, P, stock_ledger),
        ("ledger_summary", "ledger", "লেজার সারাংশ", "Ledger summary", "ধরন অনুযায়ী জমা-বাদের সারাংশ", "Movements by type, opening to closing", LINE_FILTERS, P, ledger_summary),
        ("ledger_detail", "ledger", "লেজার (বিস্তারিত)", "Ledger detail", "প্রতিটি লেনদেনের সূত্র, গ্রহীতা ও ভাউচারসহ", "Every entry with its reference, party and voucher", LINE_FILTERS, P, ledger_detail),
    )  # fmt: skip
    for code, group, bn, en, dbn, den, filters, perm, run in spec:
        register(Report(code, group, bn, en, dbn, den, filters, perm, run))


register_all()
