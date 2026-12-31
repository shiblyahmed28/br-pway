"""13.1: a posted paper is undone only by an opposite entry that the AEN/SAEN approved. Every kind, what goes back with
it, who may ask and answer, and what is refused."""

from __future__ import annotations

import uuid
from decimal import Decimal as D

import pytest

from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_store import selectors_limits, services_reverse
from apps.br_store.models import AuditSheet, BrReqIssue, ReversalRequest
from apps.br_store.tests import test_audit, test_move, test_stock_in
from apps.br_store.tests import test_requisitions as req_tests
from apps.br_store.tests.test_direct_out import World
from apps.inventory.models import InventoryBalance, InventoryTransaction, TransactionState
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db

REV = "/reversals/"


@pytest.fixture
def w(org):
    world = World(org, build_store(org))
    world.stock(1000)
    return world


def on_hand(w, status="AVAILABLE", pool="IMP"):
    rows = InventoryBalance.objects.filter(
        warehouse=w.store.office.warehouse, item=w.store.item, status__code=status, pool__code=pool
    )
    return sum((r.on_hand for r in rows), D(0))


def ask(w, kind, paper, reason="ভুল পরিমাণ", client=None):
    return send(client or w.sk, "post", REV, {"kind": kind, "paper": str(paper), "reason": reason})


def reverse(w, kind, paper):
    """Asked by the keeper, approved by the AEN."""
    res = ask(w, kind, paper)
    assert res.status_code == 201, res.json()
    w.approve(res.json()["id"], w.aen)
    done = send(w.sk, "get", f"{REV}{res.json()['id']}/").json()
    assert done["stage"] == "DONE" and done["reversal_number"], done
    return done


def receipt(w, qty="10"):
    pk = test_stock_in.make(w, qty=qty)["id"]
    assert test_stock_in.go(w, pk, "submit").status_code == 200
    w.approve(pk, w.incharge)
    w.approve(pk, w.aen)
    return pk


def posted_out(w, qty=30):
    pk = w.create(qty)["id"]
    w.go(pk, "submit")
    assert w.finish(pk).json()["stage"] == "POSTED"
    return pk


# ---------------------------------------------------------------- each kind
def test_a_receipt(org, w):
    pk = receipt(w)
    assert on_hand(w) == 1010
    done = reverse(w, "stock_in", pk)
    assert on_hand(w) == 1000
    row = next(x for x in send(w.sk, "get", "/stock-in/").json()["results"] if x["id"] == pk)
    assert row["stage"] == "REVERSED" and row["reversal"]["number"] == done["reversal_number"]
    request = ReversalRequest.objects.get()
    assert request.transaction.state == TransactionState.REVERSED  # both papers stay and point at each other
    assert request.transaction.reversed_by == request.reversal
    assert ask(w, "stock_in", pk).status_code == 404  # done once


def drawn(w):
    return sum(d.qty for d in selectors_limits.drawn(w.org, w.store.office, w.man))


def test_a_direct_stock_out_no_longer_counts_in_the_month(org, w):
    w.limit()
    pk = posted_out(w)
    assert on_hand(w) == 970 and drawn(w) == 30
    reverse(w, "direct_out", pk)
    assert on_hand(w) == 1000 and drawn(w) == 0
    assert w.get(pk)["stage"] == "REVERSED"


def test_an_issue_with_a_return_is_refused_until_the_return_is_reversed(org, w):
    pk = posted_out(w)

    def back(qty):
        body = {"item": str(w.store.item.pk), "qty": qty, "reason": "বাড়তি"}
        return send(w.sk, "post", f"/direct-out/{pk}/return/", body)

    first = back("5")
    assert first.status_code == 201
    assert ask(w, "direct_out", pk).status_code == 400  # it waits for the In-Charge: the items are on their way back
    w.approve(first.json()["id"], w.incharge)
    refused = ask(w, "direct_out", pk)
    assert refused.status_code == 400 and refused.json()["error"]["details"][0]["code"] == "came_back"
    reverse(w, "return", first.json()["id"])
    assert w.get(pk)["returns"][0]["reversal"]["stage"] == "DONE"  # it stays in the list
    assert back("30").status_code == 201  # the whole quantity may come back again


def test_a_written_off_damage_is_free_stock_again(org, w):
    pk = test_move.damage(w).json()["id"]
    w.approve(pk, w.aen)
    assert on_hand(w) == 950
    reverse(w, "damage", pk)
    assert on_hand(w) == 1000 and on_hand(w, "DAMAGED") == 0
    assert send(w.sk, "get", f"/damage/{pk}/").json()["stage"] == "REVERSED"


def test_a_category_move(org, w):
    pk = test_move.move(w).json()["id"]
    w.approve(pk, w.aen)
    assert on_hand(w) == 900 and on_hand(w, pool="SAR") == 100
    reverse(w, "category_move", pk)
    assert on_hand(w) == 1000 and on_hand(w, pool="SAR") == 0


def test_a_count(org, w):
    pk = test_audit.start(w).json()["id"]
    test_audit.count(w, pk, "990")
    assert send(w.sk, "post", f"/audits/{pk}/submit/").status_code == 200
    w.approve(pk, w.incharge)
    w.approve(pk, w.aen)
    assert on_hand(w) == 990
    reverse(w, "count", pk)
    assert on_hand(w) == 1000 and AuditSheet.objects.get().stage == "REVERSED"


def test_the_issue_of_a_requisition(org):
    from apps.warehouses.models import Location
    from apps.warehouses.services import update_location

    world = req_tests.ReqWorld(org, build_store(org))
    for place in Location.objects.filter(warehouse=world.store.office.warehouse, is_virtual=False):
        update_location(None, place, {"is_pickable": True})
    world.stock(1000)
    world.req = holder(org, "REQ-CML")
    world.rc, world.ic = client_for(world.req, org), client_for(world.incharge, org)
    pk = req_tests.approved(world, "20", "20")
    req_tests.hand_out(world, pk)
    made = BrReqIssue.objects.get()
    reverse(world, "requisition_issue", made.pk)
    doc = send(world.sk, "get", f"/requisitions/{pk}/").json()
    assert doc["issues"][0]["reversed"] and doc["issues"][0]["reversal"]["stage"] == "DONE"
    assert doc["state"] == "APPROVED"  # it waits for its items again


# ---------------------------------------------------------------- who asks, who answers
def test_nobody_answers_a_reversal_they_asked_for(org, w):
    pk = receipt(w)
    res = ask(w, "stock_in", pk, client=client_for(w.incharge, org))
    assert res.status_code == 201
    inbox = send(client_for(w.incharge, org), "get", "/approvals/inbox/").json()
    assert not [x for x in inbox["results"] if x["type"] == "br_reversal"]


def test_only_the_store_asks_and_only_for_its_own_papers(org, w):
    pk = receipt(w)
    other = client_for(holder(org, "SK-LKM"), org)
    assert ask(w, "stock_in", pk, client=other).status_code == 404
    assert ask(w, "stock_in", pk, client=client_for(w.aen, org)).status_code == 403
    row = ask(w, "stock_in", pk).json()
    assert send(other, "get", REV).json()["results"] == []
    for step in ("", "submit/", "cancel/"):
        body = {"reason": "x"} if step == "submit/" else None
        assert send(other, "post" if step else "get", f"{REV}{row['id']}/{step}", body).status_code == 404


# ---------------------------------------------------------------- refused, sent back, taken back
def test_input_is_checked(org, w):
    pk = receipt(w)
    assert ask(w, "stock_in", pk, reason=" ").status_code == 400
    assert ask(w, "opening", pk).status_code == 400  # a count corrects the opening stock
    assert ask(w, "stock_in", uuid.uuid4()).status_code == 404
    draft = test_stock_in.make(w)["id"]
    assert ask(w, "stock_in", draft).status_code == 404  # not posted: it is cancelled instead
    assert ask(w, "stock_in", pk).status_code == 201
    twice = ask(w, "stock_in", pk)
    assert twice.status_code == 400 and twice.json()["error"]["details"][0]["code"] == "open_exists"


def test_a_request_that_was_sent_back_is_corrected_by_its_writer(org, w):
    pk = ask(w, "stock_in", receipt(w)).json()["id"]
    assert send(w.sk, "post", f"{REV}{pk}/submit/", {"reason": "x"}).status_code == 409  # nobody sent it back
    w.approve(pk, w.aen, "RETURN", "কোন চালান?")
    got = send(w.sk, "get", f"{REV}{pk}/").json()
    assert got["stage"] == "SENT_BACK" and got["note"] == "কোন চালান?"
    ssae = client_for(w.incharge, org)
    assert send(ssae, "post", f"{REV}{pk}/submit/", {"reason": "x"}).status_code == 403
    assert send(w.sk, "post", f"{REV}{pk}/submit/", {"reason": "চালান ১২-এর ভুল"}).json()["stage"] == "WAITING"
    w.approve(pk, w.aen)
    assert on_hand(w) == 1000


def test_a_refused_or_taken_back_request_leaves_the_paper(org, w):
    paper = receipt(w)
    pk = ask(w, "stock_in", paper).json()["id"]
    w.approve(pk, w.aen, "REJECT", "ঠিক আছে")
    assert on_hand(w) == 1010
    pk = ask(w, "stock_in", paper).json()["id"]  # a new request may follow
    assert send(w.sk, "post", f"{REV}{pk}/cancel/").json()["stage"] == "CANCELLED"
    assert send(w.sk, "post", f"{REV}{pk}/cancel/").status_code == 409
    assert on_hand(w) == 1010 and InventoryTransaction.objects.filter(txn_type="REVERSAL").count() == 0


def test_stock_that_is_gone_cannot_be_taken_back(org, w):
    """Stock never goes below zero: the approval is refused and nothing changes."""
    request = ask(w, "stock_in", receipt(w, "500")).json()["id"]
    moved = test_move.move(w, "1200").json()["id"]
    w.approve(moved, w.aen)
    from core.common.exceptions import ApiError

    with pytest.raises(ApiError) as refused:
        w.approve(request, w.aen)
    assert refused.value.code == "insufficient_stock"
    assert on_hand(w) == 300 and ReversalRequest.objects.get().stage == "WAITING"


def test_every_kind_has_a_word_on_the_screen():
    import json
    from pathlib import Path

    from django.conf import settings

    root = Path(settings.BASE_DIR).parent / "frontend/src/i18n"
    if not root.exists():
        pytest.skip("the web app is not mounted here")
    for lang in ("bn", "en"):
        said = json.loads((root / lang / "br-store.json").read_text(encoding="utf-8"))["rev"]["kind"]
        assert set(said) == set(services_reverse.KINDS)


def test_the_inbox_shows_the_paper_and_the_reason(org, w):
    pk = ask(w, "stock_in", receipt(w), reason="ভুল রেট").json()["id"]
    got = send(client_for(w.aen, org), "get", f"/approvals/{pk}/").json()
    assert {"reversal_of", "reason"} <= {f["key"] for f in got["facts"]} and len(got["lines"]) == 1
    row = next(
        x for x in send(client_for(w.aen, org), "get", "/approvals/inbox/").json()["results"] if x["document_id"] == pk
    )
    assert (row["detail_bn"], row["detail_en"]) == ("স্টক ইন · ভুল রেট", "Stock in · ভুল রেট")
