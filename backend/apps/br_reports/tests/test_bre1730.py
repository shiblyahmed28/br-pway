"""6.2: the B.R.E/1730 data (closing = opening + receipts - issues against the ledger), ft-in, order, PDF and Excel."""

from __future__ import annotations

import io
import re
from decimal import Decimal as D

import pytest
from django.db.models import Sum
from django.utils import timezone
from openpyxl import load_workbook
from pypdf import PdfReader

from apps.br_org.models import Office
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_reports import bre1730, bre_render
from apps.br_reports.bre1730 import DHAKA
from apps.br_store.tests.test_direct_out import w  # noqa: F401  (fixture)
from apps.br_transfer.tests.test_transfer import lab  # noqa: F401  (fixture)
from apps.inventory.models import InventoryMovement
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db


def figures(ret):
    """Everything the return says, to compare two of them."""
    return [(s.pool_code, r.item_code, r.grade, r.opening, r.receipts, r.issues) for s in ret.sections for r in s.rows]


def paper(ret):
    return "".join(bre_render.html(ret))


def this_month():
    today = timezone.now().astimezone(DHAKA)
    return today.year, today.month


def ledger_closing(office):
    rows = (
        InventoryMovement.objects.filter(warehouse=office.warehouse)
        .exclude(status__code="IN_TRANSIT")
        .values("item_id", "pool_id", "grade_id")
        .annotate(q=Sum("qty_delta"))
    )
    return {(r["item_id"], r["pool_id"], r["grade_id"]): r["q"] for r in rows}


def test_closing_is_opening_plus_receipts_minus_issues_and_matches_the_ledger(org, w):  # noqa: F811
    w.limit()
    doc = w.create(100)
    w.go(doc["id"], "submit")
    w.finish(doc["id"])
    year, month = this_month()
    ret = bre1730.build_return(w.store.office, year, month)
    assert [s.pool_code for s in ret.sections] == ["IMP"]
    (row,) = ret.sections[0].rows
    assert row.opening == 0 and row.received == D(2000) and row.issued == D(100)
    assert row.closing == row.opening + row.received - row.issued == D(1900)
    assert row.issues[0].voucher.startswith("54.01.") and row.issues[0].qty == D(100)
    ledger = ledger_closing(w.store.office)
    assert dict(ledger) == {(w.store.item.pk, w.store.pool("IMP").pk, row_grade(w, row)): row.closing}


def row_grade(world, row):
    first = InventoryMovement.objects.filter(warehouse=world.store.office.warehouse).first()
    assert first is not None
    return first.grade_id


def _undo(txn):
    from apps.inventory.services.posting import reverse_transaction

    return reverse_transaction(txn, None, "wrong entry").transaction


def test_a_document_reversed_in_its_own_month_is_not_printed(org, w):  # noqa: F811
    """6.2 / D-BR-077: the issue and its reversal both disappear; the balance is what the ledger says."""
    now = timezone.now().astimezone(DHAKA)
    office = w.store.office
    before = figures(bre1730.build_return(office, now.year, now.month))
    issued = w.store.issue(30).transaction
    assert figures(bre1730.build_return(office, now.year, now.month)) != before
    _undo(issued)
    assert figures(bre1730.build_return(office, now.year, now.month)) == before


def test_a_reversal_of_an_earlier_months_document_is_still_printed(org, w):  # noqa: F811
    from datetime import timedelta

    from django.db import connection

    now = timezone.now().astimezone(DHAKA)
    issued = w.store.issue(30).transaction
    last_month = now.replace(day=1) - timedelta(days=3)
    with connection.cursor() as cur:  # the ledger refuses updates; move the posted issue to last month at the table
        cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cur.execute("ALTER TABLE inventory_inventorymovement DISABLE TRIGGER USER")
        cur.execute("UPDATE inventory_inventorymovement SET counts_on = %s WHERE txn_id = %s", [last_month, issued.pk])
        cur.execute("ALTER TABLE inventory_inventorymovement ENABLE TRIGGER USER")
        cur.execute("SET CONSTRAINTS ALL DEFERRED")
    _undo(issued)
    row = bre1730.build_return(w.store.office, now.year, now.month).sections[0].rows[0]
    assert row.opening == D(-30) and row.closing == D(2000)  # the store received 2000 this month
    assert D(30) in [e.qty for e in row.receipts]  # the undo comes back in as an entry
    old = bre1730.build_return(w.store.office, last_month.year, last_month.month).sections[0].rows[0]
    assert [e.qty for e in old.issues] == [D(30)]  # and the month already sent does not change


def test_a_later_month_opens_with_the_closing_of_the_one_before(org, w):  # noqa: F811
    year, month = this_month()
    nxt = (year + (month == 12), month % 12 + 1)
    ret = bre1730.build_return(w.store.office, *nxt)
    (row,) = ret.sections[0].rows
    assert row.opening == D(2000) and row.receipts == [] and row.issues == [] and row.closing == D(2000)
    earlier = (year - (month == 1), 12 if month == 1 else month - 1)
    assert bre1730.build_return(w.store.office, *earlier).sections == []


def test_a_transfer_is_an_issue_at_the_sender_and_a_receipt_at_the_receiver(org, lab):  # noqa: F811
    order = lab.made(200)
    lab.leave(order["id"], "ssae_lkm")
    year, month = this_month()
    sender = bre1730.build_return(lab.lkm.office, year, month).sections[0].rows[0]
    assert sender.issued == D(200) and sender.issues[0].party == lab.cml.office.name_bn
    assert sender.issues[0].voucher.startswith("54.01.")
    assert bre1730.build_return(lab.cml.office, year, month).sections == []  # on the road: not in the store yet
    lab.arrive(order["id"], "sk_cml", 200)
    receiver = bre1730.build_return(lab.cml.office, year, month).sections[0].rows[0]
    assert receiver.received == D(200) and receiver.receipts[0].party == lab.lkm.office.name_bn
    assert receiver.closing == D(200)


def test_rows_are_ordered_by_item_code_and_feet_inches_are_spelled(org, w):  # noqa: F811
    year, month = this_month()
    ret = bre1730.build_return(w.store.office, year, month)
    rows = ret.sections[0].rows
    assert [r.item_code for r in rows] == sorted(r.item_code for r in rows)
    row = rows[0]
    row.ft_in = True
    row.opening = D("12.5")
    assert "১২ ফুট ৬ ইঞ্চি" in paper(ret)


def test_the_pdf_and_the_excel_hold_the_same_figures(org, w):  # noqa: F811
    """14.3: every cell of every item line stands in both, category by category."""
    from html import unescape

    w.store.issue(30)
    w.store.post("RECEIPT", w.store.line(12, "CON", "SH"))
    year, month = this_month()
    ret = bre1730.build_return(w.store.office, year, month)
    pages = bre_render.html(ret)
    book = load_workbook(io.BytesIO(bre_render.xlsx(ret)))
    assert [s.title for s in book.worksheets] == ["1-IMP", "2-SAR", "3-CON", "4-PET", "5-RLF"]
    seen = 0
    for page, sheet, section in zip(pages, book.worksheets, ret.form, strict=True):
        body = page[page.index("<tbody>") : page.index("</tbody>")]
        printed = [
            [unescape(c) for c in re.findall(r"<td class=\w>(.*?)</td>", line)]
            for line in re.findall(r"<tr class=\w>(.*?)</tr>", body)
        ]
        rows = sheet.iter_rows(min_row=bre_render.FIRST_LINE, max_col=13, values_only=True)
        excel = [["" if c is None else str(c) for c in row] for row in rows]
        if section.rows:
            assert printed == excel
            seen += len(printed)
        else:
            assert bre_render.NOTHING in body and bre_render.NOTHING in excel[0]
    assert seen == 2
    assert bre_render.pdf(ret).startswith(b"%PDF")


def test_the_file_serves_pdf_excel_and_one_category_and_hides_other_stores(org, w):  # noqa: F811
    from apps.br_reports.models import MonthlyReturn

    year, month = this_month()
    row = MonthlyReturn.objects.create(
        organization=org, office=w.store.office, year=year, month=month, due_on=timezone.now().date(),
        drafted_at=timezone.now(),
    )  # fmt: skip
    url = f"/monthly-returns/{row.pk}/file/"
    whole = send(w.sk, "get", url + "?fmt=pdf")
    assert whole["Content-Type"] == "application/pdf" and len(PdfReader(io.BytesIO(whole.content)).pages) == 5
    assert "spreadsheetml" in send(w.sk, "get", url + "?fmt=xlsx")["Content-Type"]
    one = send(w.sk, "get", url + "?fmt=pdf&pool=IMP")
    assert len(PdfReader(io.BytesIO(one.content)).pages) == 1
    assert send(w.sk, "get", url + "?fmt=pdf&pool=NONE").status_code == 404
    shown = send(w.sk, "get", f"/monthly-returns/{row.pk}/").json()["pools"]
    assert [(p["code"], p["rows"]) for p in shown] == [("IMP", 1), ("SAR", 0), ("CON", 0), ("PET", 0), ("RLF", 0)]
    assert (shown[4]["name_bn"], shown[4]["name_en"]) == ("রিলিফ ট্রেন স্টক", "Relief Train Stock")  # BUG-228
    other = client_for(holder(org, "SK-LKM"), org)
    assert send(other, "get", url + "?fmt=pdf").status_code == 404
    assert Office.objects.filter(key="SSAE/WAY-LKM").exists()


def test_the_district_of_the_header_is_the_division_code_not_the_sub_division(org, w):  # noqa: F811
    from apps.br_reports.bre_render import division_code

    assert w.store.office.parent.level.code != "DIV"
    code = division_code(w.store.office)
    assert code and code == w.store.office.parent.parent.display_code
    year, month = this_month()
    assert f"জেলা: {code}" in paper(bre1730.build_return(w.store.office, year, month))


def test_the_code_printed_on_the_return_opens_a_public_page_with_its_state(org, w):  # noqa: F811
    from rest_framework.test import APIClient

    from apps.br_reports.models import MonthlyReturn

    year, month = this_month()
    ret = bre1730.build_return(w.store.office, year, month)
    code = bre_render.verification(ret)
    anon = APIClient()
    assert anon.get(f"/api/v1/br/verify/challan/{code}/").status_code == 404  # no return row yet
    MonthlyReturn.objects.create(
        organization=org, office=w.store.office, year=year, month=month, due_on=timezone.now().date(),
        drafted_at=timezone.now(),
    )  # fmt: skip
    page = anon.get(f"/api/v1/br/verify/challan/{code}/")
    assert page.status_code == 200 and "B.R.E/1730" in page.content.decode()
    assert w.store.office.name_bn in page.content.decode()
    wrong = code[:-1] + ("1" if code[-1] == "0" else "0")
    assert anon.get(f"/api/v1/br/verify/challan/{wrong}/").status_code == 404  # a wrong hash stays closed


def test_a_scale_of_the_item_or_of_the_store_wins_over_the_condition(org, w):  # noqa: F811
    from apps.br_items import services as item_services
    from apps.br_items.models import ItemOfficeSetting

    def printed():
        ret = bre1730.build_return(w.store.office, *this_month())
        (row,) = ret.sections[0].rows
        return row.sanction, bre_render.lines(row, 1)[0][3]

    assert printed() == (D(65), "৬৫")  # by condition: new
    item_services.save_profile(w.store.actor, org, w.store.item.pk, {"sanction_scale_default": D("6000")})
    assert printed() == (D(6000), "৬০০০")
    ItemOfficeSetting.objects.update_or_create(
        item=w.store.item, office=w.store.office, defaults={"sanction_scale": D("4500"), "organization": org}
    )
    assert printed() == (D(4500), "৪৫০০")


@pytest.mark.setting("br.sanction.new", "br.sanction.sh", "br.sanction.us")
def test_the_scale_follows_the_condition_and_its_settings(org, w):  # noqa: F811
    """CO-233: New 65, S/H 60, U/S 50 unless the Admin changes them, for every store or for one."""
    from core.settings_registry import selectors as settings_selectors
    from core.settings_registry import services as settings_services

    for grade in ("SH", "US"):
        w.store.post("RECEIPT", w.store.line(10, "IMP", grade))

    def printed():
        ret = bre1730.build_return(w.store.office, *this_month())
        return {r.grade: bre_render.lines(r, 1)[0][3] for r in ret.sections[0].rows}

    assert printed() == {"NEW": "৬৫", "SH": "৬০", "US": "৫০"}
    w.set("br.sanction.new", 70)
    w.set("br.sanction.sh", 40)
    w.set("br.sanction.us", 0)
    assert printed() == {"NEW": "৭০", "SH": "৪০", "US": "০"}
    settings_services.set_value(
        w.admin, "br.sanction.new", 99, organization=org, warehouse_id=w.store.office.warehouse_id
    )
    settings_selectors.bump_version()
    assert printed()["NEW"] == "৯৯"


def test_several_items_pools_and_grades_make_their_own_rows_and_each_balance_matches_the_ledger(org, w):  # noqa: F811
    """6.2: one section per pool, one row per item and grade, in item order; every closing equals the ledger; every
    receipt and every issue is one entry of its own (no merging of two receipts)."""
    from apps.br_items.tests.world import build_store

    other = build_store(org, name="Zeta bolt").item
    store = w.store
    store.post("RECEIPT", store.line(100, "IMP", "US"))  # same item, another condition
    store.post("RECEIPT", store.line(30, "CON", "NEW"))  # same item, another pool
    store.post("RECEIPT", store.line(20, "IMP", "NEW", item=other))
    store.post("RECEIPT", store.line(5, "IMP", "NEW", item=other))  # a second receipt of the same line
    store.post("ISSUE", store.line(8, "IMP", "NEW", issue=True, item=other))
    year, month = this_month()
    ret = bre1730.build_return(store.office, year, month)
    assert [s.pool_code for s in ret.sections] == ["IMP", "CON"]  # in the order of the form
    flat = [(s.pool_code, r.item_code, r.grade, r.closing) for s in ret.sections for r in s.rows]
    assert len(flat) == 4  # CON: item NEW; IMP: item NEW (the opening 2000) and US, other NEW
    assert sorted(c for *_, c in flat) == sorted(ledger_closing(store.office).values())  # each balance is the ledger's
    pair = next(r for s in ret.sections for r in s.rows if r.item_code == other.code)
    assert [e.qty for e in pair.receipts] == [D(20), D(5)] and [e.qty for e in pair.issues] == [D(8)]
    assert pair.closing == D(17)
    for section in ret.sections:
        codes = [r.item_code for r in section.rows]
        assert codes == sorted(codes)
