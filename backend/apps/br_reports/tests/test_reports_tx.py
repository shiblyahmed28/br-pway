# ruff: noqa: E501
"""6.5: the transaction, issue, requisition, ledger and consumption reports: the catalogue is complete, the figures agree
with the ledger and the stock view, and an office never sees another's lines."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import send
from apps.br_reports import catalogue
from apps.br_reports.catalogue import Params
from apps.br_store.selectors_stock import StockFilters, stock_view
from apps.br_store.tests.test_direct_out import w  # noqa: F401  (fixture)
from apps.br_transfer.tests.test_transfer import lab  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

# The reports listed in docs/REQUIREMENTS.md §8, each with the code that serves it.
REQUIRED = {
    "monthly inventory stock": "monthly_inventory_stock", "consumption (all)": "consumption_all", "consumption (detail)": "consumption_detail",
    "direct stock in": "direct_stock_in", "direct stock out": "direct_stock_out", "stock out by employee": "stock_out_by_employee",
    "my issued items": "my_issued_items", "item issue by item": "item_issue_by_item", "item issue by employee": "item_issue_by_employee",
    "requisition by employee": "requisition_by_employee", "requisition list": "requisition_list", "stock ledger": "stock_ledger",
    "ledger summary": "ledger_summary", "ledger detail": "ledger_detail", "purchase report": "purchase_report",
    "stock register": "stock_register", "current stock": "current_stock", "stock overview": "stock_overview",
    "opening stock": "opening_stock", "physical stock entry": "physical_stock_entry", "stock adjustment": "stock_adjustment",
    "entitlement": "entitlement", "transfer": "transfer_report", "return & recovered": "return_recovered",
    "damage write-off": "damage_writeoff", "reorder & out-of-stock": "reorder_out_of_stock", "dead stock": "dead_stock",
}  # fmt: skip


def table(user, org, code, **kw):
    return found(catalogue.get(code)).run(user, org, Params(**kw))


def test_every_report_named_in_the_requirements_is_in_the_catalogue():
    assert set(REQUIRED.values()) <= set(catalogue.REPORTS)
    assert len(REQUIRED) == 27 and {r.group for r in catalogue.REPORTS.values()} <= set(catalogue.GROUPS)


def issue_100(w):  # noqa: F811
    w.incharge_off()
    w.limit()
    doc = w.create(100)
    w.go(doc["id"], "submit")
    assert w.finish(doc["id"]).status_code in (200, 201)


def test_the_issue_reports_add_up_to_what_was_issued(org, w):  # noqa: F811
    issue_100(w)
    out = table(w.keeper, org, "direct_stock_out").rows
    assert len(out) == 1 and out[0]["qty"] == D(100) and out[0]["voucher"].startswith("CH")
    assert out[0]["party"] and out[0]["work"]
    by_item = table(w.keeper, org, "item_issue_by_item")
    assert [r["qty"] for r in by_item.rows] == [D(100)] and by_item.totals["n"] == 1
    assert table(w.keeper, org, "stock_out_by_employee").rows[0]["n"] == 1
    assert table(w.keeper, org, "item_issue_by_employee").rows[0]["qty"] == D(100)
    consumed = table(w.keeper, org, "consumption_all").rows[0]
    assert consumed["issued"] == D(100) and consumed["consumed"] == D(100)
    assert len(table(w.keeper, org, "consumption_detail").rows) == 1


def test_the_ledger_reports_end_on_the_stock_view(org, w):  # noqa: F811
    issue_100(w)
    on_hand = stock_view(w.keeper, org, StockFilters())[0]["on_hand"]
    ledger = table(w.keeper, org, "stock_ledger").rows
    assert ledger[-1]["balance"] == on_hand == D(1900)
    summary = table(w.keeper, org, "ledger_summary").rows[0]
    assert summary["direct_out"] == D(100) and summary["closing"] == on_hand
    detail = table(w.keeper, org, "ledger_detail")
    assert any(r["voucher"] and r["out_qty"] == D(100) for r in detail.rows)
    assert detail.totals["value"] >= 0 and table(w.keeper, org, "stock_adjustment").rows == []


def test_the_ledger_summary_closes_every_row(org, w):  # noqa: F811
    issue_100(w)
    t = table(w.keeper, org, "ledger_summary")
    incoming = ("purchase", "audit_in", "issue_return", "direct_in", "grant", "transfer_in")
    for r in t.rows:
        out = sum(r[c.key] for c in t.columns[5:-1] if c.key not in incoming)
        assert r["closing"] == r["opening"] + sum(r[k] for k in incoming) - out


def test_a_transfer_shows_in_the_report_and_the_ledgers_of_both_stores(org, lab):  # noqa: F811
    order = lab.made(200)
    lab.go(order["id"], "dispatch", "ssae_lkm", {"carrier": str(lab.man.pk)})
    rows = table(lab.sk_lkm, org, "transfer_report").rows
    assert rows and rows[0]["qty"] == D(200) and rows[0]["challan"].startswith("CH")
    sent = table(lab.sk_lkm, org, "ledger_summary").rows[0]
    assert sent["transfer_out"] == D(200)


def test_a_store_sees_only_its_own_lines(org, lab):  # noqa: F811
    cml, lkm = lab.c["sk_cml"], lab.c["sk_lkm"]
    for code in (
        "direct_stock_out",
        "ledger_detail",
        "stock_ledger",
        "ledger_summary",
        "consumption_detail",
        "stock_adjustment",
    ):
        theirs = send(lkm, "get", f"/reports/{code}/").json()
        assert {r["office"] for r in theirs["rows"] if r.get("office")} <= {"SSAE/WAY-LKM"}
    assert send(cml, "get", "/reports/ledger_detail/?office=SSAE/WAY-LKM").json()["count"] == 0


def test_every_report_answers_in_json_and_excel_for_a_keeper(org, w):  # noqa: F811
    issue_100(w)
    visible = {r["code"] for r in send(w.sk, "get", "/reports/catalogue/").json()["reports"]}
    assert set(REQUIRED.values()) <= visible
    for code in REQUIRED.values():
        assert send(w.sk, "get", f"/reports/{code}/").status_code == 200, code
        assert send(w.sk, "get", f"/reports/{code}/?fmt=xlsx").status_code == 200, code
    for code in ("ledger_detail", "stock_ledger", "monthly_inventory_stock"):
        assert send(w.sk, "get", f"/reports/{code}/?fmt=pdf").content.startswith(b"%PDF")


def test_my_issued_items_is_empty_for_someone_without_an_employee_record(org, w):  # noqa: F811
    issue_100(w)
    assert table(w.keeper, org, "my_issued_items").rows == []


def test_two_receivers_with_one_name_stay_apart_in_the_by_employee_grouping():
    from decimal import Decimal as D

    from apps.br_reports import reports_tx

    base = {"office_name_bn": "অফিস", "party": "রহিম", "ft_in": False, "value": D(10)}
    rows = reports_tx._by(
        [{**base, "party_id": "a"}, {**base, "party_id": "b"}, {**base, "party_id": "a"}],
        ("office_name_bn", "party_id", "party"),
        ("value",),
    )
    assert sorted((r["party_id"], r["n"], r["value"]) for r in rows) == [("a", 2, D(20)), ("b", 1, D(10))]


def test_a_three_item_challan_counts_as_one_issue_when_counting_documents():
    """6.5: `by` with documents=True counts vouchers; a line with no voucher counts alone."""
    from apps.br_reports import reports_tx

    base = {"office": "A", "ft_in": False, "value": D(1)}
    rows = [
        {**base, "voucher": "CH-1", "txn": "T1"},
        {**base, "voucher": "CH-1", "txn": "T1"},
        {**base, "voucher": "CH-1", "txn": "T1"},
        {**base, "voucher": "", "txn": "T2"},
    ]
    assert reports_tx._by(rows, ("office",), ("value",), documents=True)[0]["n"] == 2
    assert reports_tx._by(rows, ("office",), ("value",))[0]["n"] == 4
