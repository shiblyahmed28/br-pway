"""6.4: the stock group of the report catalogue: scope, totals against the selectors, and the three formats."""

from __future__ import annotations

import io
import zipfile
from decimal import Decimal as D
from xml.etree import ElementTree

import pytest
from openpyxl import load_workbook
from pypdf import PdfReader

from apps.br_org.models import Office
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import send
from apps.br_reports import catalogue, export
from apps.br_reports.catalogue import Params
from apps.br_store.selectors_stock import StockFilters, stock_view, totals
from apps.br_store.tests.test_direct_out import w  # noqa: F401  (fixture)
from apps.br_transfer.tests.test_transfer import lab  # noqa: F401  (fixture)
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db
CODES = ["current_stock", "stock_overview", "stock_register", "opening_stock", "reorder_out_of_stock", "dead_stock"]


def table(user, org, code, **kw):
    return found(catalogue.get(code)).run(user, org, Params(**kw))


def test_the_catalogue_lists_the_six_stock_reports_for_a_viewer(org, w):  # noqa: F811
    data = send(w.sk, "get", "/reports/catalogue/").json()
    assert set(CODES) <= {r["code"] for r in data["reports"] if r["group"] == "stock"}
    assert all(set(r["formats"]) == {"json", "pdf", "xlsx", "docx"} for r in data["reports"])


def test_current_stock_totals_match_the_stock_view(org, w):  # noqa: F811
    t = table(w.keeper, org, "current_stock")
    rows = stock_view(w.keeper, org, StockFilters())
    assert len(t.rows) == len(rows) == 1
    assert t.totals["value"] == totals(rows)["value"] and t.rows[0]["on_hand"] == D(2000)


def test_the_register_balances_and_splits_receipts_and_issues(org, w):  # noqa: F811
    w.incharge_off()
    w.limit()
    doc = w.create(100)
    w.go(doc["id"], "submit")
    w.finish(doc["id"])
    row = table(w.keeper, org, "stock_register").rows[0]
    assert row["opening"] == 0 and row["purchase"] == D(2000) and row["issued"] == D(100)
    assert row["current"] == row["opening"] + row["purchase"] - row["issued"] == D(1900)
    on_hand = stock_view(w.keeper, org, StockFilters())[0]["on_hand"]
    assert row["current"] == on_hand  # the register agrees with the stock view


def test_the_register_opens_with_what_was_there_before_the_period(org, w):  # noqa: F811
    from datetime import date, timedelta

    from django.utils import timezone

    from apps.br_reports.bre1730 import DHAKA

    tomorrow = timezone.now().astimezone(DHAKA).date() + timedelta(days=1)
    row = table(w.keeper, org, "stock_register", day_from=tomorrow, day_to=tomorrow + timedelta(days=5)).rows[0]
    assert row["opening"] == D(2000) and row["current"] == D(2000) and row["purchase"] == 0
    assert isinstance(tomorrow, date)


@pytest.mark.setting("br.dead_stock.months")
def test_reorder_and_dead_stock_pick_the_right_lines(org, w):  # noqa: F811
    w.set("br.dead_stock.months", 1)
    assert table(w.keeper, org, "dead_stock").rows == []  # stock came in today
    assert table(w.keeper, org, "reorder_out_of_stock").rows == []  # 2000 in stock, no level set
    from apps.br_items.models import ReorderLevel

    ReorderLevel.objects.create(
        organization=org, item=w.store.item, pool=w.store.pool("IMP"), office=w.store.office, level=D(5000)
    )
    (row,) = table(w.keeper, org, "reorder_out_of_stock").rows
    assert row["shortage"] == D(3000) and row["state"] == "রিঅর্ডারের নিচে"


def test_only_stock_leaving_makes_it_live_a_receipt_does_not(org, w):  # noqa: F811
    """6.4 / D-BR-075: dead stock counts idle time from the last issue or transfer out, not from any entry."""
    from datetime import timedelta

    from django.db import connection
    from django.utils import timezone

    w.set("br.dead_stock.months", 1)
    old = timezone.now() - timedelta(days=90)
    with connection.cursor() as cur:  # the ledger refuses updates through the ORM's guard; age it at the table
        cur.execute("SET CONSTRAINTS ALL IMMEDIATE")  # run the pending checks first, or ALTER TABLE is refused
        cur.execute("ALTER TABLE inventory_inventorymovement DISABLE TRIGGER USER")
        cur.execute("UPDATE inventory_inventorymovement SET posted_at = %s", [old])
        cur.execute("ALTER TABLE inventory_inventorymovement ENABLE TRIGGER USER")
        cur.execute("SET CONSTRAINTS ALL DEFERRED")
    (row,) = table(w.keeper, org, "dead_stock").rows
    assert row["months"] >= 2
    w.store.receive(5)  # a receipt today: the line is still idle
    assert len(table(w.keeper, org, "dead_stock").rows) == 1
    w.store.post("AUDIT_ADJUSTMENT", w.store.line(2, issue=True))  # a count shortage today is not use either
    assert len(table(w.keeper, org, "dead_stock").rows) == 1
    w.store.issue(1)  # an issue today: it moved
    assert table(w.keeper, org, "dead_stock").rows == []


def test_opening_stock_and_overview_are_scoped_and_total(org, w):  # noqa: F811
    t = table(w.keeper, org, "stock_overview")
    assert [r["office"] for r in t.rows] == [w.store.office.key] and t.totals["lines"] == 1
    assert table(w.keeper, org, "opening_stock").columns[0].key == "office_name_bn"


def test_the_overview_adds_a_subtotal_per_division_and_zone(org, w):  # noqa: F811
    """6.4 / D-BR-076: each division and zone closes with the sum of its stores; the grand total counts a store once."""
    from apps.br_org.tests.test_scope import holder

    officer = holder(org, "DG-HQ")
    t = table(officer, org, "stock_overview")
    stores = [r for r in t.rows if not r.get("subtotal")]
    sums = {r["office"]: r for r in t.rows if r.get("subtotal")}
    den, zone = w.store.office.parent.parent, w.store.office.parent.parent.parent
    assert (den.level.code, zone.level.code) == ("DIV", "ZONE") and {den.key, zone.key} <= set(sums)
    assert sums[den.key]["lines"] == sums[zone.key]["lines"] == t.totals["lines"] == 1
    assert sums[den.key]["value"] == t.totals["value"] == sum(r["value"] for r in stores)
    assert set(Office.objects.filter(key__in=sums).values_list("level__code", flat=True)) == {"DIV", "ZONE"}
    assert len(stores) > 1
    order = [r["office"] for r in t.rows]
    assert order.index(w.store.office.key) < order.index(den.key) < order.index(zone.key)
    assert send(client_for(officer, org), "get", "/reports/stock_overview/").json()["count"] == len(stores)
    book = load_workbook(io.BytesIO(export.xlsx(t, "")))
    bold = {r[0].value: r[0].font.bold for r in book.active.iter_rows(min_row=4)}
    assert bold[sums[den.key]["path"]] and not bold[stores[0]["path"]]
    assert '<tr class="s">' in export.html(t, "")


def test_a_den_gets_the_subtotal_of_the_division_but_not_of_the_zone(org, w):  # noqa: F811
    from core.accounts.models import User

    den = w.store.office.parent.parent
    officer = User.objects.get(username="uden1-ctg")  # made by the fixture
    sums = [r["office"] for r in table(officer, org, "stock_overview").rows if r.get("subtotal")]
    assert sums == [den.key]  # a zone figure would hold only this division's stores


def test_another_store_sees_none_of_this_stores_figures(org, lab):  # noqa: F811
    cml_user, lkm_user = lab.c["sk_cml"], lab.c["sk_lkm"]
    for code in CODES:
        mine = send(cml_user, "get", f"/reports/{code}/").json()
        theirs = send(lkm_user, "get", f"/reports/{code}/").json()
        assert mine["count"] >= 0 and theirs["count"] >= 0
        keys = {r.get("office") for r in theirs["rows"] if r.get("office")}
        assert keys <= {"SSAE/WAY-LKM"}
    assert send(cml_user, "get", "/reports/current_stock/?office=SSAE/WAY-LKM").json()["count"] == 0


def test_every_report_downloads_in_the_three_formats(org, w):  # noqa: F811
    w.incharge_off()
    for code in CODES:
        pdf = send(w.sk, "get", f"/reports/{code}/?fmt=pdf")
        assert pdf["Content-Type"] == "application/pdf" and pdf.content.startswith(b"%PDF")
        assert len(PdfReader(io.BytesIO(pdf.content)).pages) >= 1
        book = load_workbook(io.BytesIO(send(w.sk, "get", f"/reports/{code}/?fmt=xlsx").content))
        assert book.worksheets[0].cell(row=3, column=1).value
        word = send(w.sk, "get", f"/reports/{code}/?fmt=docx").content
        with zipfile.ZipFile(io.BytesIO(word)) as z:
            document = z.read("word/document.xml").decode()
            assert "বাংলাদেশ রেলওয়ে" in document and "<w:tblHeader/>" in document  # the head row repeats per page
            assert "NUMPAGES" in z.read("word/footer1.xml").decode()  # page n / m in the footer
            assert "footer1.xml" in z.read("word/_rels/document.xml.rels").decode()
            ElementTree.fromstring(z.read("word/footer1.xml"))  # well-formed
    assert send(w.sk, "get", "/reports/current_stock/?fmt=odt").status_code == 400
    assert send(w.sk, "get", "/reports/nope/").status_code == 404
    assert send(w.sk, "get", "/reports/stock_register/?from=bad").status_code == 400


def test_the_exporters_print_bangla_digits_and_feet_inches(org, w):  # noqa: F811
    t = table(w.keeper, org, "current_stock")
    t.rows[0]["ft_in"] = True
    t.rows[0]["on_hand"] = D("12.5")
    page = export.html(t, "কুমিল্লা")
    assert "বাংলাদেশ রেলওয়ে" in page and "১২ ফুট ৬ ইঞ্চি" in page and "কুমিল্লা" in page
    book = load_workbook(io.BytesIO(export.xlsx(t, "")))
    assert isinstance(book.worksheets[0].cell(row=4, column=12).value, float)  # Excel keeps raw numbers


def test_quantity_totals_are_dropped_when_the_rows_count_in_more_than_one_unit(org, w):  # noqa: F811
    from unittest import mock

    from apps.br_reports import reports_stock

    cols = [catalogue.Column("opening", "শুরু", "Opening", "qty"), catalogue.Column("value", "মূল্য", "Value", "money")]
    rows = [{"item_code": "A"}, {"item_code": "B"}]
    keys = ("opening", "value")
    with mock.patch.object(reports_stock, "Item") as item:
        item.objects.filter.return_value.values.return_value.distinct.return_value.count.return_value = 2
        assert reports_stock.one_unit_totals(cols, rows, keys) == ("value",)
        item.objects.filter.return_value.values.return_value.distinct.return_value.count.return_value = 1
        assert reports_stock.one_unit_totals(cols, rows, keys) == keys
    assert reports_stock.one_unit_totals(cols, [], keys) == keys  # no rows: nothing to mix


def test_a_pool_move_has_its_own_register_columns(org, w):  # noqa: F811
    """6.4 / D-BR-079: a move inside the store is not mixed with transfers and count adjustments."""
    from apps.br_store import services
    from apps.br_store.tests.test_move import move

    services.save_override(w.admin, org, w.store.office, "pool_move", incharge=False, inspection=None)
    assert move(w, "100").status_code == 201
    rows = {r["pool"]: r for r in table(w.keeper, org, "stock_register").rows}
    assert rows["IMP"]["pool_out"] == rows["SAR"]["pool_in"] == D(100)
    assert rows["IMP"]["out_other"] == rows["SAR"]["in_other"] == 0
    assert (rows["IMP"]["current"], rows["SAR"]["current"]) == (D(1900), D(100))


def test_the_screen_gets_the_english_names_too(org, w):  # noqa: F811
    row = send(w.sk, "get", "/reports/current_stock/").json()["rows"][0]
    assert row["office_name_en"].isascii() and row["office_name_bn"] and row["item_name_en"]
    paths = [r["path_en"] for r in send(w.sk, "get", "/reports/stock_overview/").json()["rows"]]
    assert paths and all(p.isascii() for p in paths)


def test_known_words_are_translated_and_typed_text_is_not(org, w):  # noqa: F811
    from apps.br_reports.english import CATEGORY_EN, with_english
    from apps.br_reports.ledger import CATEGORY_BN

    assert CATEGORY_EN.keys() == CATEGORY_BN.keys()  # a new kind needs both names
    row = {"kind": CATEGORY_BN["audit_out"], "party": "গ্যাং 74", "closed": "না", "reason": "ক্ষয়", "qty": 3}
    total = {"path": f"উপমোট: {w.store.office.name_bn}"}
    assert with_english(org, [total])[0]["path_en"] == f"Subtotal: {w.store.office.name_en}"
    assert with_english(org, [row]) == [
        {**row, "kind_en": "Audit (shortage)", "party_en": "Gang 74", "closed_en": "No"}
    ]
