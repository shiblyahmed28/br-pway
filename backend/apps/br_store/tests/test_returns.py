"""13.7: unused items come back (docs/WORKFLOW.md, "Other store work"): the requester or the keeper says so, the Store
In-Charge answers, and the items are usable stock again in the category and condition they left in."""

from __future__ import annotations

import uuid
from decimal import Decimal as D

import pytest

from apps.br_comms.models import Delivery
from apps.br_org.models import Employee
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import error_code, send
from apps.br_org.tests.test_scope import holder
from apps.br_store import approval_notices
from apps.br_store.models import BrReturn
from apps.br_store.tests.test_requisitions import R, approved, hand_out, on_hand, step, w  # noqa: F401
from apps.inventory.models import InventoryBalance
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db

URL = "/returns/"


def collected(w):  # noqa: F811
    """12 of the 2000 in stock were handed out."""
    pk = approved(w)
    hand_out(w, pk)
    return pk


def asked(w, pk, qty="5", **more):  # noqa: F811
    res = step(w.rc, pk, "return-request", line_no=1, qty=qty, **more)
    assert res.status_code == 201, res.json()
    return res.json()


def can_return(w):  # noqa: F811
    return sum(float(x["can_return"]) for x in send(w.rc, "get", "/m/returnable/").json()["results"])


def told(code, person):
    return Delivery.objects.filter(event_code=code, recipient=person).exists()


# ---------------------------------------------------------------- the requester asks
def test_what_a_requester_brings_back_is_stock_again_when_the_incharge_agrees(
    org, w, django_capture_on_commit_callbacks  # noqa: F811
):
    approval_notices.connect()
    pk = collected(w)
    with django_capture_on_commit_callbacks(execute=True):
        paper = asked(w, pk, reason="বেশি ছিল")
    assert paper["stage"] == "WAITING" and on_hand(w) == 1988  # nothing moved yet
    assert told("br.req.return_requested", w.keeper) and told("br.approval.next_step", w.incharge)
    assert can_return(w) == 7
    line = send(w.rc, "get", f"{R}{pk}/").json()["lines"][0]
    assert (float(line["can_return"]), float(line["returned"])) == (7, 0)  # what waits is not offered again
    with django_capture_on_commit_callbacks(execute=True):
        w.approve(paper["id"], w.incharge)
    row = BrReturn.objects.get()
    assert row.stage == "POSTED" and on_hand(w) == 1993
    line = found(row.document).lines.get()
    assert (line.pool.code, line.grade.code, line.qty) == ("IMP", "NEW", D(5))  # as it was handed out
    assert told("br.paper.approved", w.req) and can_return(w) == 7
    assert float(send(w.rc, "get", f"{R}{pk}/").json()["lines"][0]["returned"]) == 5


def test_a_refused_return_says_why_and_the_quantity_may_be_asked_again(
    org, w, django_capture_on_commit_callbacks  # noqa: F811
):
    approval_notices.connect()
    paper = asked(w, collected(w))
    with django_capture_on_commit_callbacks(execute=True):
        w.approve(paper["id"], w.incharge, "REJECT", "ব্যবহৃত মাল")
    mine = send(w.rc, "get", "/m/returnable/").json()
    assert mine["asked"][0]["stage"] == "REJECTED" and mine["asked"][0]["note"] == "ব্যবহৃত মাল"
    assert told("br.paper.rejected", w.req) and on_hand(w) == 1988 and can_return(w) == 12


def test_a_return_that_was_sent_back_is_corrected_by_its_writer(org, w):  # noqa: F811
    paper = asked(w, collected(w), qty="12")
    url = f"{URL}{paper['id']}/submit/"
    assert send(w.rc, "post", url, {"qty": "3"}).status_code == 409  # it still waits
    w.approve(paper["id"], w.incharge, "RETURN", "৩টি পাওয়া গেছে")
    assert send(w.sk, "post", url, {"qty": "3"}).status_code == 403  # the store did not write it
    assert send(client_for(holder(org, "SK-LKM"), org), "post", url, {"qty": "3"}).status_code == 404
    assert send(w.rc, "post", url, {"qty": "13"}).status_code == 400  # more than was handed out
    again = send(w.rc, "post", url, {"qty": "3"})
    assert again.status_code == 200 and again.json()["stage"] == "WAITING" and again.json()["note"] == ""
    w.approve(paper["id"], w.incharge)
    assert on_hand(w) == 1991 and can_return(w) == 9


def test_the_writer_withdraws_a_return_until_it_is_answered(org, w):  # noqa: F811
    paper = asked(w, collected(w))
    url = f"{URL}{paper['id']}/cancel/"
    assert send(w.sk, "post", url).status_code == 403
    assert send(w.rc, "post", url).json()["stage"] == "CANCELLED" and can_return(w) == 12
    assert send(w.rc, "post", url).status_code == 409
    other = asked(w, str(BrReturn.objects.get().requisition_id))
    w.approve(other["id"], w.incharge)
    assert send(w.rc, "post", f"{URL}{other['id']}/cancel/").status_code == 409  # posted: only a reversal undoes it


def test_what_waits_from_the_phone_is_not_written_down_by_the_store_again(org, w):  # noqa: F811
    pk = collected(w)
    paper = asked(w, pk)
    assert step(w.sk, pk, "return", line_no=1, qty="12").status_code == 400
    assert step(w.sk, pk, "return", line_no=1, qty="7").status_code == 201
    w.approve(paper["id"], w.incharge)
    assert on_hand(w) == 1993


# ---------------------------------------------------------------- the store writes it down
def test_the_keeper_writes_it_and_the_requester_hears_the_answer(
    org, w, django_capture_on_commit_callbacks  # noqa: F811
):
    Employee.objects.filter(pk=w.man.pk).update(user=w.req)
    pk = collected(w)
    paper = step(w.sk, pk, "return", line_no=1, qty="2").json()["returns"][0]
    assert paper["mine"] is True and paper["stage"] == "WAITING"
    with django_capture_on_commit_callbacks(execute=True):
        w.approve(paper["id"], w.incharge)
    assert on_hand(w) == 1990 and told("br.req.return_accepted", w.req)


def test_what_the_incharge_wrote_goes_to_the_aen(org, w):  # noqa: F811
    """CO-249: nobody approves their own entry."""
    paper = step(w.ic, collected(w), "return", line_no=1, qty="2").json()["returns"][0]
    assert send(w.ic, "get", "/approvals/inbox/").json()["results"] == []
    w.approve(paper["id"], w.aen)
    assert on_hand(w) == 1990


def test_returns_are_limited_to_what_was_issued_less_what_came_back(org, w):  # noqa: F811
    pk = collected(w)
    assert step(w.sk, pk, "return", line_no=1, qty="13").status_code == 400
    assert step(w.sk, pk, "return", line_no=1, qty="8").status_code == 201
    over = step(w.sk, pk, "return", line_no=1, qty="5")
    assert over.status_code == 400 and over.json()["error"]["details"][0]["code"] == "over_returned"
    assert step(w.sk, pk, "return", line_no=9, qty="1").status_code == 404
    assert step(w.sk, pk, "return", line_no=1, qty="0").status_code == 400
    assert step(w.sk, pk, "return", line_no=1, qty="4").status_code == 201


def test_nothing_can_be_returned_before_an_issue(org, w):  # noqa: F811
    assert step(w.sk, approved(w), "return", line_no=1, qty="1").status_code == 409


def test_unused_items_of_a_direct_stock_out_come_back_to_each_category_they_left(org, w):  # noqa: F811
    """D-BR-054: a return against the challan. 60 left from Imprest and 40 as S/H from S A Return."""
    _hold(w, 500, "SAR", "SH")
    item = str(w.store.item.pk)
    doc = w.create(60, extra_lines=[{"item": item, "pool": "SAR", "grade": "SH", "qty": "40"}])
    w.go(doc["id"], "submit")
    url = f"/direct-out/{doc['id']}/return/"
    assert send(w.sk, "post", url, {"item": item, "qty": "1"}).status_code == 404  # nothing went out yet
    assert w.finish(doc["id"]).status_code == 200
    over = send(w.sk, "post", url, {"item": item, "qty": "101"})
    assert over.status_code == 400 and "over_returned" in str(over.json())
    assert send(w.sk, "post", url, {"item": str(uuid.uuid4()), "qty": "1"}).status_code == 400
    made = send(w.sk, "post", url, {"item": item, "qty": "70", "reason": "কাজ শেষ"})
    assert made.status_code == 201, made.json()
    w.approve(made.json()["id"], w.incharge)

    def held(pool, grade):
        rows = InventoryBalance.objects.filter(
            warehouse=w.store.office.warehouse, item=w.store.item, status__code="AVAILABLE",
            pool__code=pool, grade__code=grade,
        )  # fmt: skip
        return sum(r.on_hand for r in rows)

    assert (held("IMP", "NEW"), held("SAR", "SH")) == (2000, 470)  # 60 of 60, and 10 of 40
    assert w.get(doc["id"])["returns"][0]["stage"] == "POSTED"


def _hold(w, qty, pool, grade):  # noqa: F811
    """Stock of another category and condition."""
    from dataclasses import replace

    from apps.inventory.models import StockGrade

    line = w.store.line(qty, pool)
    w.store.post("RECEIPT", replace(line, grade_id=StockGrade.objects.get(organization=w.org, code=grade).pk))


# ---------------------------------------------------------------- the page of the store
def test_the_list_of_returns_is_office_bound_and_not_for_requesters(org, w):  # noqa: F811
    paper = asked(w, collected(w))
    rows = send(w.sk, "get", URL).json()["results"]
    assert [x["id"] for x in rows] == [paper["id"]] and rows[0]["mine"] is False
    assert send(w.sk, "get", f"{URL}?stage=POSTED").json()["results"] == []
    assert send(client_for(holder(org, "SK-LKM"), org), "get", URL).json()["results"] == []
    assert error_code(send(w.rc, "get", URL)) == "permission_denied"


def test_the_incharge_reads_item_quantity_and_paper_before_answering(org, w):  # noqa: F811
    paper = asked(w, collected(w), reason="বেশি ছিল")
    row = send(w.ic, "get", "/approvals/inbox/").json()["results"][0]
    assert row["document_id"] == paper["id"] and w.store.item.code in row["detail_en"]
    seen = send(w.ic, "get", f"/approvals/{row['id']}/").json()
    assert {f["key"] for f in seen["facts"]} == {"left_on", "reason"}
    assert [(x["item_code"], float(x["qty"]), x["pool"], x["grade"]) for x in seen["lines"]] == [
        (w.store.item.code, 5, "IMP", "NEW")
    ]
