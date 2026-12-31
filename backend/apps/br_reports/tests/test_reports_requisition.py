"""6.5: the requisition reports and the receipt reports on real rows (figures and office scope)."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_reports import catalogue
from apps.br_reports.catalogue import Params
from apps.br_store.tests.test_requisitions import approved, hand_out, make, sent, step, w  # noqa: F401  (fixture)
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db


def table(user, org, code, **kw):
    return found(catalogue.get(code)).run(user, org, Params(**kw))


def test_the_requisition_list_has_one_row_per_requisition_with_its_state(org, w):  # noqa: F811
    assert table(w.keeper, org, "requisition_list").rows == []
    make(w)  # a draft
    pk = approved(w, "20", "12")
    rows = table(w.keeper, org, "requisition_list").rows
    assert len(rows) == 2
    assert {r["number"] for r in rows if r.get("number")} and len({r["state"] for r in rows}) == 2
    hand_out(w, pk)
    assert len(table(w.keeper, org, "requisition_list").rows) == 2  # an issue adds no row, the state moves on


def test_requisitions_by_employee_count_each_requesters_states(org, w):  # noqa: F811
    make(w)
    approved(w, "20", "12")
    (row,) = table(w.keeper, org, "requisition_by_employee").rows
    assert row["total"] == 2 and row["total"] == row["done"] + row["open"] + row["closed"]


def test_the_entitlement_report_lists_the_rules_each_request_was_checked_against(org, w):  # noqa: F811
    from apps.workflow.models import RequisitionLine

    pk = sent(w, "20")
    assert table(w.keeper, org, "entitlement").rows == []  # no rule applies to this item
    line = RequisitionLine.objects.get(requisition_id=pk)
    line.entitlement = [
        {"rule": "Fish plate", "mode": "LIMIT", "allowed": "30", "used": "10", "asked": "20", "period": "YEAR"}
    ]
    line.save()
    (row,) = table(w.keeper, org, "entitlement").rows
    assert (row["allowed"], row["used"], row["asked"]) == (D(30), D(10), D(20)) and row[
        "rule"
    ] == "Fish plate"  # was a crash


def test_direct_stock_in_and_purchase_reports_total_the_receipts_of_their_own_kind(org, w):  # noqa: F811
    stock_in = table(w.keeper, org, "direct_stock_in")
    purchase = table(w.keeper, org, "purchase_report")
    assert all(r["qty"] > 0 for r in stock_in.rows + purchase.rows)
    assert not {r["voucher"] for r in stock_in.rows if r.get("voucher")} & {
        r["voucher"] for r in purchase.rows if r.get("voucher")
    }  # a receipt is in one report only


def test_the_requisition_reports_hide_other_stores(org, w):  # noqa: F811
    sent(w, "20")
    other = client_for(holder(org, "SK-LKM"), org)
    for code in ("requisition_list", "requisition_by_employee", "entitlement"):
        assert send(other, "get", f"/reports/{code}/").json()["rows"] == [], code
    assert D(len(send(w.sk, "get", "/reports/requisition_list/").json()["rows"])) == 1
