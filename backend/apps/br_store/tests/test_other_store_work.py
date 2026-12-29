"""13.7: one test per row of the table "Other store work" in docs/WORKFLOW.md, from the entry to the result: who
starts, who is asked, and what stands in the books at the end. The details are tested in the module of each paper."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from apps.br_items.models import OpeningSession
from apps.br_org.tests.test_api import error_code, send
from apps.br_store.tests import test_answers, test_audit, test_move, test_stock_in
from apps.br_store.tests.test_direct_out import CML, World
from apps.br_store.tests.test_requisitions import approved, hand_out, on_hand, step
from apps.br_store.tests.test_requisitions import w as store  # noqa: F401
from apps.workflow.models import ApprovalInstance
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db


@pytest.fixture
def w(org):
    return test_answers._world(org)


def asks(pk, person, *not_these):
    """The paper waits for this person now, and for none of the others."""
    waiting = {str(x) for x in ApprovalInstance.objects.filter(document_id=pk).latest("created_at").waiting_on}
    return str(person.pk) in waiting and not waiting & {str(x.pk) for x in not_these}


def test_purchase_requisition(org, w):
    ssae = client_for(w.incharge, org)
    line = {"item": str(w.store.item.pk), "pool": "IMP", "qty": "5", "est_rate": "50"}
    body = {"office": CML, "justification": "দরকার", "lines": [line]}
    pk = send(ssae, "post", "/purchase-requisitions/", body).json()["id"]
    assert send(ssae, "post", f"/purchase-requisitions/{pk}/submit/").status_code == 200
    assert asks(pk, w.aen, w.keeper, w.incharge)
    test_answers.answer(org, pk, "APPROVE")  # the AEN, then the DEN
    done = send(client_for(w.incharge, org), "get", f"/purchase-requisitions/{pk}/").json()
    steps = ApprovalInstance.objects.get(document_id=pk).steps
    assert [s["resolver"].split(":")[-1] for s in steps][-1] == "division" and len(steps) == 2
    assert done["status"] == "APPROVED_AWAITING_SUPPLY", done


def test_unused_items_returned(org, store):  # noqa: F811
    pk = approved(store)
    hand_out(store, pk)
    paper = step(store.rc, pk, "return-request", line_no=1, qty="4").json()
    assert asks(paper["id"], store.incharge, store.keeper, store.aen) and on_hand(store) == 1988
    store.approve(paper["id"], store.incharge)
    assert on_hand(store) == 1992


def test_recovered_old_material(org, w):
    pk = test_stock_in._issue_expecting(w, expected="10")
    made = test_stock_in.recovered(w, pk, 6, "SH")["id"]
    assert test_stock_in.go(w, made, "submit").status_code == 200
    assert asks(made, w.incharge, w.keeper, w.aen)  # as stock in: the In-Charge, then the AEN
    test_answers.answer(org, made, "APPROVE")
    assert test_audit.on_hand(w, "SAR", "SH") == 6
    state = w.get(pk)["recovery"]
    assert float(state["sh"]) == 6 and float(state["open"]) == 4


def test_damage_or_loss(org, w):
    pk = test_move.damage(w).json()["id"]
    assert test_move.qty(w) == 950 and asks(pk, w.aen, w.keeper, w.incharge)  # blocked at once
    w.approve(pk, w.aen)
    assert test_move.qty(w) == 950 and test_move.qty(w, "DAMAGED") == 0


def test_move_between_stock_categories(org, w):
    pk = test_move.move(w).json()["id"]
    assert test_move.qty(w, pool="SAR") == 0 and asks(pk, w.aen, w.keeper, w.incharge)
    w.approve(pk, w.aen)
    assert test_move.qty(w, pool="SAR") == 100 and send(w.sk, "get", f"/pool-moves/{pk}/").json()["challan_no"]


def test_physical_count(org, w):
    pk, writer = test_answers.count(org, w)
    assert writer == w.keeper and asks(pk, w.incharge, w.keeper, w.aen) and test_audit.on_hand(w) == 1000
    w.approve(pk, w.incharge)
    assert asks(pk, w.aen, w.keeper, w.incharge)
    w.approve(pk, w.aen)
    assert test_audit.on_hand(w) == 990


def test_opening_stock_is_locked_and_a_later_mistake_is_corrected_by_a_count(org):
    w = World(org, test_answers.build_store(org))
    pk, writer = test_answers.opening(org, w)
    assert writer == w.keeper and asks(pk, w.incharge, w.keeper, w.aen)
    w.approve(pk, w.incharge)
    assert asks(pk, w.aen, w.keeper, w.incharge) and test_audit.on_hand(w) == 0
    w.approve(pk, w.aen)
    assert test_audit.on_hand(w) == 5 and OpeningSession.objects.get().status == "LOCKED"
    line = {"item": str(w.store.item.pk), "pool": "IMP", "grade": "NEW", "qty": "9", "unit_rate": "10"}
    assert error_code(send(w.sk, "put", f"/opening/{CML}/lines/", {"lines": [line]})) == "session_locked"
    sheet = test_audit.start(w).json()["id"]
    assert test_audit.count(w, sheet, "4", "শুরুর হিসাবে ভুল").status_code == 200
    assert send(w.sk, "post", f"/audits/{sheet}/submit/").status_code == 200
    w.approve(sheet, w.incharge)
    w.approve(sheet, w.aen)
    assert test_audit.on_hand(w) == D(4)
