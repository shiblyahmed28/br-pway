# ruff: noqa: E501
"""br_reports: the stock group of the report catalogue (6.4): current stock, stock overview, stock register, opening
stock, reorder and out of stock, dead stock. Every one starts from the offices the caller reaches with `br.stock.view`
(`selectors_stock.stores_in_reach`), so another office's figures never appear."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import Max, Min, Q, Sum
from django.utils import timezone

from apps.br_items.models import OpeningLine, OpeningStatus
from apps.br_org import selectors as org_selectors
from apps.br_org.models import Office
from apps.br_store.models import BrDamage, BrReceiptInfo, ReceiptKind
from apps.br_store.selectors_stock import PERMISSION, StockFilters, stock_view, stores_in_reach
from apps.inventory.models import InventoryMovement
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Item
from core.accounts.models import User
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from . import labels
from .bre1730 import DHAKA
from .catalogue import Column, Params, Report, Table, register

ZERO = Decimal("0")
STOCK_FILTERS = ("office", "pool", "grade", "q")


def _offices(user: User, organization: Organization, params: Params) -> list[Office]:
    offices = stores_in_reach(user, organization)
    if params.offices:
        offices = offices.filter(key__in=params.offices)
    return list(offices.order_by("key"))


def _filters(params: Params, **more: Any) -> StockFilters:
    return StockFilters(offices=params.offices, pool=params.pool, grade=params.grade, q=params.q, **more)


def _sum(rows: list[dict[str, Any]], *keys: str) -> dict[str, Decimal]:
    return {k: sum((Decimal(r[k]) for r in rows), ZERO) for k in keys}


def _day(value: date, end: bool = False) -> datetime:
    return datetime.combine(value + timedelta(days=1 if end else 0), time.min, tzinfo=DHAKA)


# ---------------------------------------------------------------- 1. current stock
CURRENT_COLUMNS = [
    Column("office_name_bn", "অফিস", "Store"), Column("item_code", "কোড", "Code"), Column("item_name_bn", "আইটেম", "Item"),
    Column("pool", "ক্যাটাগরি", "Category"), Column("grade", "অবস্থা", "Condition"), Column("unrestricted", "বিধিনিষেধহীন", "Free", "qty"),
    Column("reserved", "সংরক্ষিত", "Reserved", "qty"), Column("quality", "মান পরিদর্শন", "Quality", "qty"),
    Column("blocked", "অবরুদ্ধ", "Blocked", "qty"), Column("returns", "ফেরত", "Returns", "qty"),
    Column("in_transfer", "স্থানান্তরে", "In transfer", "qty"), Column("on_hand", "মোট", "On hand", "qty"),
    Column("value", "মূল্য (৳)", "Value", "money"),
]  # fmt: skip


def _ft(organization: Organization) -> set[str]:
    return set(masterdata_selectors.ft_in_unit_codes(organization))


def _with_flags(organization: Organization, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ft = _ft(organization)
    return [{**r, "ft_in": r["uom"] in ft} for r in rows]


def current_stock(user: User, organization: Organization, params: Params) -> Table:
    rows = _with_flags(organization, stock_view(user, organization, _filters(params)))
    return Table("বর্তমান মজুদ", "Current stock", CURRENT_COLUMNS, rows, {"value": _sum(rows, "value")["value"]})


# ---------------------------------------------------------------- 2. stock overview (by office hierarchy)
def _path(office: Office, cache: dict[Any, Office]) -> str:
    names: list[str] = []
    node: Office | None = office
    seen: set[Any] = set()
    while node is not None and node.pk not in seen:
        seen.add(node.pk)
        names.append(node.name_bn)
        node = cache.get(node.parent_id) if node.parent_id else None
    return " / ".join(reversed(names))


SUBTOTAL_LEVELS = ("DIV", "ZONE")  # inner first: a division closes before its zone (D-BR-076)
OVERVIEW_SUMS = ("lines", "value", "below", "out")


def _above(office: Office, level: str, cache: dict[Any, Office]) -> Office | None:
    node: Office | None = office
    seen: set[Any] = set()
    while node is not None and node.pk not in seen:
        if node.level.code == level:
            return node
        seen.add(node.pk)
        node = cache.get(node.parent_id) if node.parent_id else None
    return None


def with_subtotals(
    rows: list[dict[str, Any]], offices: dict[str, Office], everyone: dict[Any, Office], visible: set[Any]
) -> list[dict[str, Any]]:
    """The store rows with a subtotal row after each division and each zone. An office the user may not see gets no
    subtotal: its figure would hold only the stores in the user's reach and still read as the whole office."""

    def groups(row: dict[str, Any]) -> list[Office | None]:
        found = [_above(everyone[offices[row["office"]].pk], level, everyone) for level in SUBTOTAL_LEVELS]
        return [o if o is not None and o.pk in visible else None for o in found]

    def order(row: dict[str, Any]) -> tuple[Any, ...]:  # zone, then division, then store; offices with none come last
        division, zone = groups(row)
        keys = [(o is None, _path(o, everyone) if o else "", o.key if o else "") for o in (zone, division)]
        return (*keys, row["path"], row["office"])

    rows = sorted(rows, key=order)
    out: list[dict[str, Any]] = []
    for i, row in enumerate(rows):
        out.append(row)
        here = groups(row)
        after = groups(rows[i + 1]) if i + 1 < len(rows) else [None, None]
        for n, office in enumerate(here):
            # a division also closes when its zone does
            if office is not None and any(a != b for a, b in zip(here[n:], after[n:], strict=True)):
                mine = [r for r in rows if groups(r)[n] == office]
                sums = _sum(mine, *OVERVIEW_SUMS)
                out.append({"path": f"উপমোট: {office.name_bn}", "office": office.key, "subtotal": True, **sums})
    return out


def stock_overview(user: User, organization: Organization, params: Params) -> Table:
    stock = stock_view(user, organization, _filters(params))
    offices = {o.key: o for o in _offices(user, organization, params)}
    everyone = {o.pk: o for o in Office.objects.filter(organization=organization).select_related("level")}
    visible = set(org_selectors.office_qs(user, organization, PERMISSION).values_list("pk", flat=True))
    per: dict[str, dict[str, Any]] = {}
    for r in stock:
        x = per.setdefault(r["office"], {"lines": 0, "value": ZERO, "below": 0, "out": 0})
        x["lines"] += 1
        x["value"] += r["value"]
        x["below"] += 1 if r["below_reorder"] else 0
        x["out"] += 1 if r["out_of_stock"] else 0
    rows = []
    for key, office in offices.items():
        x = per.get(key, {"lines": 0, "value": ZERO, "below": 0, "out": 0})
        rows.append(
            {
                "path": _path(office, everyone),
                "office": key,
                "lines": x["lines"],
                "value": x["value"],
                "below": x["below"],
                "out": x["out"],
            }
        )
    totals = _sum(rows, *OVERVIEW_SUMS)  # before the subtotal rows go in
    rows = with_subtotals(rows, offices, everyone, visible)
    cols = [
        Column("path", "অফিস (উপরের অফিস থেকে)", "Office (from the top)"), Column("lines", "আইটেম লাইন", "Item lines", "int"),
        Column("value", "মূল্য (৳)", "Value", "money"), Column("below", "রিঅর্ডারের নিচে", "Below reorder", "int"),
        Column("out", "মজুদ শেষ", "Out of stock", "int"),
    ]  # fmt: skip
    return Table("মজুদ এক নজরে (অফিস অনুযায়ী)", "Stock overview", cols, rows, totals)


def one_unit_totals(cols: list[Column], rows: list[dict[str, Any]], keys: tuple[str, ...]) -> tuple[str, ...]:
    """The total columns that may be printed: quantity totals are dropped when the rows count in more than one unit
    (feet, numbers and kilograms must not be added into one figure)."""
    kinds = {c.key: c.kind for c in cols}
    if any(kinds.get(k) == "qty" for k in keys):
        codes = {r["item_code"] for r in rows if r.get("item_code")}
        if codes and Item.objects.filter(code__in=codes).values("base_uom_id").distinct().count() > 1:
            return tuple(k for k in keys if kinds.get(k) != "qty")
    return keys


# ---------------------------------------------------------------- 3. stock register
REGISTER_COLUMNS = [
    Column("office_name_bn", "অফিস", "Store"), Column("item_code", "কোড", "Code"), Column("item_name_bn", "আইটেম", "Item"),
    Column("pool", "ক্যাটাগরি", "Category"), Column("grade", "অবস্থা", "Condition"), Column("opening", "প্রারম্ভিক", "Opening", "qty"),
    Column("purchase", "ক্রয়/প্রাপ্তি", "Purchase", "qty"), Column("returned", "স্টোরে ফেরত", "Return to store", "qty"),
    Column("pool_in", "ক্যাটাগরি পরিবর্তন (জমা)", "Category change in", "qty"), Column("in_other", "অন্য প্রাপ্তি", "In (other)", "qty"),
    Column("issued", "ইস্যু", "Issued", "qty"),
    Column("damage", "ক্ষতি/বাতিল", "Damage", "qty"), Column("pool_out", "ক্যাটাগরি পরিবর্তন (বাদ)", "Category change out", "qty"),
    Column("out_other", "অন্য বহির্গমন", "Out (other)", "qty"),
    Column("current", "বর্তমান", "Current", "qty"),
]  # fmt: skip
INS = ("purchase", "returned", "pool_in", "in_other")
OUTS = ("issued", "damage", "pool_out", "out_other")
MOVES = (*INS, *OUTS)
_BUCKET_IN = {"RECEIPT": "purchase", "RETURN": "returned", "TRANSFER_RECEIVE": "in_other", "POOL_MOVE": "pool_in"}
_BUCKET_OUT = {"ISSUE": "issued", "DISPOSAL": "damage", "TRANSFER_DISPATCH": "out_other", "POOL_MOVE": "pool_out"}


def _bucket(txn_type: str, qty: Decimal, recovered: bool) -> str:
    """Where a movement goes in the register. Recovered material is a return; anything else with no own column goes to
    the 'other' side by its sign."""
    if txn_type == "RECEIPT" and recovered:
        return "returned"
    table = _BUCKET_IN if qty > 0 else _BUCKET_OUT
    return table.get(txn_type, "in_other" if qty > 0 else "out_other")


def stock_register(user: User, organization: Organization, params: Params) -> Table:
    today = timezone.now().astimezone(DHAKA).date()
    start = params.day_from or today.replace(day=1)
    end = params.day_to or today
    ft = _ft(organization)
    offices = {o.warehouse_id: o for o in _offices(user, organization, params)}
    ledger = InventoryMovement.objects.filter(warehouse_id__in=list(offices)).exclude(
        Q(status__code="IN_TRANSIT") | Q(location__system_type="IN_TRANSIT") | Q(txn__txn_type="STATUS_CHANGE")
    )
    if params.pool:
        ledger = ledger.filter(pool__code=params.pool.upper())
    if params.grade:
        ledger = ledger.filter(grade__code=params.grade.upper())
    if params.q.strip():
        t = params.q.strip()
        ledger = ledger.filter(
            Q(item__code__icontains=t) | Q(item__name_en__icontains=t) | Q(item__name_bn__icontains=t)
        )
    keys = ("warehouse_id", "item_id", "pool_id", "grade_id")
    table: dict[tuple[Any, ...], dict[str, Decimal]] = defaultdict(
        lambda: dict.fromkeys(("opening", *MOVES, "current"), ZERO)
    )
    for r in ledger.filter(posted_at__lt=_day(start)).values(*keys).annotate(q=Sum("qty_delta")):
        key = tuple(r[k] for k in keys)
        table[key]["opening"] += r["q"]
    inside = ledger.filter(posted_at__gte=_day(start), posted_at__lt=_day(end, True))
    docs = set(inside.values_list("txn__source_doc_id", flat=True))
    recovered = set(
        BrReceiptInfo.objects.filter(document_id__in=docs, kind=ReceiptKind.RECOVERED).values_list(
            "document_id", flat=True
        )
    )
    written_off = set(BrDamage.objects.filter(writeoff_id__in=docs).values_list("writeoff_id", flat=True))
    for r in inside.values(*keys, "txn__txn_type", "txn__source_doc_id").annotate(q=Sum("qty_delta")):
        key = tuple(r[k] for k in keys)
        if r["txn__txn_type"] == "OPENING":
            table[key]["opening"] += r["q"]
            continue
        bucket = _bucket(r["txn__txn_type"], r["q"], r["txn__source_doc_id"] in recovered)
        if r["txn__source_doc_id"] in written_off and r["q"] < 0:  # a damage write-off posts as an adjustment out
            bucket = "damage"
        table[key][bucket] += abs(r["q"]) if bucket in OUTS else r["q"]
    from apps.inventory.models import StockGrade, StockPool
    from apps.masterdata.models import Item

    items = {i.pk: i for i in Item.objects.filter(pk__in={k[1] for k in table}).select_related("base_uom")}
    pools = {p.pk: p for p in StockPool.objects.filter(pk__in={k[2] for k in table})}
    grades = {g.pk: g for g in StockGrade.objects.filter(pk__in={k[3] for k in table})}
    rows = []
    for (wh, item_id, pool_id, grade_id), v in table.items():
        v["current"] = v["opening"] + sum((v[m] for m in INS), ZERO) - sum((v[m] for m in OUTS), ZERO)
        if all(x == 0 for x in v.values()):
            continue
        item = items[item_id]
        rows.append(
            {
                "office_name_bn": offices[wh].name_bn,
                "office": offices[wh].key,
                "item_code": item.code,
                "item_name_bn": item.name_bn or item.name_en,
                "pool": pools[pool_id].code,
                "grade": grades[grade_id].code,
                "ft_in": item.base_uom.code in ft,
                **v,
            }
        )
    rows.sort(key=lambda r: (r["office"], r["item_code"], r["pool"], r["grade"]))
    note = f"{start.isoformat()} — {end.isoformat()}"
    return Table(
        "স্টক রেজিস্টার",
        "Stock register",
        REGISTER_COLUMNS,
        rows,
        _sum(rows, *one_unit_totals(REGISTER_COLUMNS, rows, ("opening", *MOVES, "current"))),
        note,
    )


# ---------------------------------------------------------------- 4. opening stock
OPENING_COLUMNS = [
    Column("office_name_bn", "অফিস", "Store"), Column("item_code", "কোড", "Code"), Column("item_name_bn", "আইটেম", "Item"),
    Column("pool", "ক্যাটাগরি", "Category"), Column("grade", "অবস্থা", "Condition"), Column("qty", "পরিমাণ", "Quantity", "qty"),
    Column("unit_rate", "একক দর (৳)", "Unit rate", "money"), Column("value", "মূল্য (৳)", "Value", "money"),
    Column("status", "অবস্থা (সেশন)", "Session"),
]  # fmt: skip


def opening_stock(user: User, organization: Organization, params: Params) -> Table:
    ft = _ft(organization)
    offices = {o.pk: o for o in _offices(user, organization, params)}
    lines = OpeningLine.objects.filter(organization=organization, session__office_id__in=list(offices)).select_related(
        "session", "item__base_uom", "pool", "grade"
    )
    if params.pool:
        lines = lines.filter(pool__code=params.pool.upper())
    if params.grade:
        lines = lines.filter(grade__code=params.grade.upper())
    if params.q.strip():
        t = params.q.strip()
        lines = lines.filter(Q(item__code__icontains=t) | Q(item__name_en__icontains=t) | Q(item__name_bn__icontains=t))
    rows = []
    for ln in lines.order_by("session__office__key", "item__code", "pool__code", "grade__code"):
        rate = ln.unit_rate or ZERO
        o = offices[ln.session.office_id]
        rows.append({"office_name_bn": o.name_bn, "item_code": ln.item.code, "item_name_bn": ln.item.name_bn or ln.item.name_en, "pool": ln.pool.code, "grade": ln.grade.code, "ft_in": ln.item.base_uom.code in ft, "qty": ln.qty, "unit_rate": ln.unit_rate, "value": (ln.qty * rate).quantize(Decimal("0.01")), "status": labels.bn(ln.session.status, OpeningStatus(ln.session.status).label)})  # fmt: skip
    return Table("প্রারম্ভিক মজুদ", "Opening stock", OPENING_COLUMNS, rows, {"value": _sum(rows, "value")["value"]})


# ---------------------------------------------------------------- 5. reorder and out of stock
REORDER_COLUMNS = [
    Column("office_name_bn", "অফিস", "Store"), Column("item_code", "কোড", "Code"), Column("item_name_bn", "আইটেম", "Item"),
    Column("pool", "ক্যাটাগরি", "Category"), Column("grade", "অবস্থা", "Condition"), Column("unrestricted", "বিধিনিষেধহীন", "Free", "qty"),
    Column("reorder_level", "রিঅর্ডার স্তর", "Reorder level", "qty"), Column("shortage", "ঘাটতি", "Shortage", "qty"),
    Column("state", "অবস্থা", "State"),
]  # fmt: skip


def reorder_and_out(user: User, organization: Organization, params: Params) -> Table:
    rows = []
    ft = _ft(organization)
    for r in stock_view(user, organization, _filters(params)):
        if not (r["below_reorder"] or r["out_of_stock"]):
            continue
        if (params.state == "out" and not r["out_of_stock"]) or (params.state == "below" and not r["below_reorder"]):
            continue  # a dashboard tile asked for one of the two lists (same counts as the tile)
        level = r["reorder_level"] or ZERO
        rows.append(
            {
                **r,
                "ft_in": r["uom"] in ft,
                "shortage": max(level - r["unrestricted"], ZERO),
                "state": "মজুদ শেষ" if r["out_of_stock"] else "রিঅর্ডারের নিচে",
            }
        )
    return Table("রিঅর্ডার ও মজুদ শেষ", "Reorder and out of stock", REORDER_COLUMNS, rows, {})


# ---------------------------------------------------------------- 6. dead stock
DEAD_COLUMNS = [
    Column("office_name_bn", "অফিস", "Store"), Column("item_code", "কোড", "Code"), Column("item_name_bn", "আইটেম", "Item"),
    Column("pool", "ক্যাটাগরি", "Category"), Column("grade", "অবস্থা", "Condition"), Column("on_hand", "মোট", "On hand", "qty"),
    Column("value", "মূল্য (৳)", "Value", "money"), Column("last_move", "সর্বশেষ নড়াচড়া", "Last movement", "date"),
    Column("months", "নিষ্ক্রিয় মাস", "Idle months", "int"),
]  # fmt: skip


LEFT_THE_STORE = Q(qty_delta__lt=0, txn__txn_type__in=("ISSUE", "TRANSFER_DISPATCH"), txn__state="POSTED")


def dead_stock(
    user: User, organization: Organization, params: Params, stock_rows: list[dict[str, Any]] | None = None
) -> Table:
    """`stock_rows`: the stock view the caller already read for the same offices (the dashboard), to skip a second one."""
    months = int(settings_selectors.get("br.dead_stock.months", org=organization))
    now = timezone.now()
    cutoff = now - timedelta(days=30 * months)
    offices = {o.key: o for o in _offices(user, organization, params)}
    source = stock_rows if stock_rows is not None else stock_view(user, organization, _filters(params))
    stock = [r for r in source if r["on_hand"] > 0]
    # D-BR-075: only an issue or a transfer out counts as moving; a receipt, count adjustment, pool move or write-off
    # does not, nor an issue that was reversed. A line that never left is as old as its first entry (fresh is not dead).
    lines = InventoryMovement.objects.filter(warehouse_id__in=[o.warehouse_id for o in offices.values()])
    keys = ("warehouse_id", "item_id", "pool_id", "grade_id")
    left = {
        (r["warehouse_id"], r["item_id"], r["pool_id"], r["grade_id"]): r["m"]
        for r in lines.filter(LEFT_THE_STORE).values(*keys).annotate(m=Max("posted_at"))
    }
    first = {
        (r["warehouse_id"], r["item_id"], r["pool_id"], r["grade_id"]): r["m"]
        for r in lines.values(*keys).annotate(m=Min("posted_at"))
    }
    last: dict[tuple[Any, ...], Any] = {k: left.get(k, v) for k, v in first.items()}
    from apps.inventory.models import StockGrade, StockPool

    pools = {p.code: p.pk for p in StockPool.objects.filter(organization=organization)}
    grades = {g.code: g.pk for g in StockGrade.objects.filter(organization=organization)}
    ft = _ft(organization)
    rows = []
    for r in stock:
        office = offices[r["office"]]
        moved = last.get((office.warehouse_id, uuid_of(r["item"]), pools[r["pool"]], grades[r["grade"]]))
        if moved is not None and moved >= cutoff:
            continue
        idle = int((now - moved).days // 30) if moved else None
        rows.append(
            {
                **r,
                "ft_in": r["uom"] in ft,
                "last_move": moved.astimezone(DHAKA).date().isoformat() if moved else "",
                "months": idle if idle is not None else months,
            }
        )
    rows.sort(key=lambda r: (r["office"], r["item_code"], r["pool"], r["grade"]))
    return Table(
        "অচল মজুদ",
        "Dead stock",
        DEAD_COLUMNS,
        rows,
        {"value": _sum(rows, "value")["value"]},
        f"≥ {months} মাস নড়াচড়া নেই",
    )


def uuid_of(value: Any) -> Any:
    import uuid

    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def register_all() -> None:
    spec = (
        ("current_stock", "বর্তমান মজুদ", "Current stock", "প্রতিটি স্টোরের আইটেম, ক্যাটাগরি ও অবস্থা অনুযায়ী মজুদ", "Stock per store, item, category and condition", STOCK_FILTERS, current_stock),
        ("stock_overview", "মজুদ এক নজরে", "Stock overview", "অফিসের স্তর অনুযায়ী মজুদের সারাংশ", "Stock summary down the office hierarchy", ("office", "pool", "grade"), stock_overview),
        ("stock_register", "স্টক রেজিস্টার", "Stock register", "প্রারম্ভিক, প্রাপ্তি, ইস্যু, ক্ষতি ও বর্তমান", "Opening, receipts, issues, damage and current", (*STOCK_FILTERS, "from", "to"), stock_register),
        ("opening_stock", "প্রারম্ভিক মজুদ", "Opening stock", "স্টোরের প্রারম্ভিক মজুদ", "The opening stock of each store", STOCK_FILTERS, opening_stock),
        ("reorder_out_of_stock", "রিঅর্ডার ও মজুদ শেষ", "Reorder and out of stock", "রিঅর্ডার স্তরের নিচে বা শেষ হয়ে যাওয়া আইটেম", "Items below the reorder level or gone", STOCK_FILTERS, reorder_and_out),
        ("dead_stock", "অচল মজুদ", "Dead stock", "দীর্ঘদিন নড়াচড়াহীন মজুদ", "Stock with no movement for a long time", STOCK_FILTERS, dead_stock),
    )  # fmt: skip
    for code, bn, en, dbn, den, filters, run in spec:
        register(Report(code, "stock", bn, en, dbn, den, filters, PERMISSION, run))


register_all()
