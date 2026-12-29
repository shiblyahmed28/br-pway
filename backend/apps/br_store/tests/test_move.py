"""4.6: damage write-off with approval (stock blocked until approved) and the move between pools with a challan."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_store.models import BrDamage, PoolTransfer
from apps.br_store.tests.test_direct_out import CML, World
from apps.inventory.models import InventoryBalance, InventoryMovement
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db

DMG, MOVE = "/damage/", "/pool-moves/"


@pytest.fixture
def w(org):
    world = World(org, build_store(org))
    world.stock(1000)
    return world


def qty(w, status="AVAILABLE", pool="IMP", grade="NEW"):
    rows = InventoryBalance.objects.filter(
        warehouse=w.store.office.warehouse, item=w.store.item, status__code=status, pool__code=pool, grade__code=grade
    )
    return sum((r.on_hand for r in rows), D(0))


def damage(w, n="50", client=None, reason="ভেঙে গেছে", **more):
    line = {"item": str(w.store.item.pk), "pool": "IMP", "grade": "NEW", "qty": n, **more}
    return send(client or w.sk, "post", DMG, {"office": CML, "lines": [line], "reason": reason})


def move(w, n="100", client=None, reason="ক্যাটাগরি বদল", **more):
    line = {"item": str(w.store.item.pk), "grade": "NEW", "from_pool": "IMP", "to_pool": "SAR", "qty": n, **more}
    return send(client or w.sk, "post", MOVE, {"office": CML, "lines": [line], "reason": reason})


# ---------------------------------------------------------------- damage
def test_a_damage_report_blocks_the_stock_and_approval_writes_it_off(org, w):
    res = damage(w)
    assert res.status_code == 201 and res.json()["stage"] == "WAITING"
    assert qty(w) == D(950) and qty(w, "DAMAGED") == D(50)  # blocked: nobody can issue it
    pk = res.json()["id"]
    w.approve(pk, w.aen)  # the only step: the In-Charge is not asked (docs/WORKFLOW.md)
    done = send(w.sk, "get", f"{DMG}{pk}/").json()
    assert done["stage"] == "WRITTEN_OFF" and qty(w, "DAMAGED") == D(0) and qty(w) == D(950)
    assert BrDamage.objects.get().writeoff is not None


def test_a_damage_report_of_the_incharge_goes_straight_to_the_sub_division(org, w):
    """Chrome walk 6: it was refused, as nobody else could give the In-Charge step (D-BR-088)."""
    w.set("br.enforce.incharge_damage", True)
    res = damage(w, client=client_for(w.incharge, org))
    assert res.status_code == 201, res.json()
    assert qty(w, "DAMAGED") == 50
    w.approve(res.json()["id"], w.aen)
    assert qty(w, "DAMAGED") == 0


def test_a_rejected_damage_report_gives_the_stock_back(org, w):
    pk = damage(w).json()["id"]
    w.approve(pk, w.aen, "REJECT", "not damaged")
    got = send(w.sk, "get", f"{DMG}{pk}/").json()
    assert got["stage"] == "REJECTED" and got["note"] == "not damaged"
    assert qty(w) == D(1000) and qty(w, "DAMAGED") == D(0)


def test_a_damage_report_can_be_cancelled_once(org, w):
    pk = damage(w).json()["id"]
    assert send(w.sk, "post", f"{DMG}{pk}/cancel/").json()["stage"] == "CANCELLED"
    assert qty(w) == D(1000)
    assert send(w.sk, "post", f"{DMG}{pk}/cancel/").status_code == 409


def test_damage_input_is_checked(org, w):
    assert damage(w, reason="").status_code == 400
    assert damage(w, n="5000").status_code == 400  # more than the store has
    assert damage(w, n="0").status_code == 400
    assert damage(w, pool="ZZ").status_code == 400
    assert qty(w) == D(1000)


def test_damage_is_office_bound(org, w):
    pk = damage(w).json()["id"]
    other = client_for(holder(org, "SK-LKM"), org)
    assert send(other, "get", f"{DMG}{pk}/").status_code == 404
    assert send(other, "post", f"{DMG}{pk}/cancel/").status_code == 404
    assert send(other, "get", DMG).json()["results"] == []
    assert damage(w, client=other).status_code == 404
    assert send(client_for(w.aen, org), "get", DMG).status_code == 403


# ---------------------------------------------------------------- pool move
def moved(w, **kw):
    """Sent by the keeper, approved by the AEN."""
    res = move(w, **kw)
    assert res.status_code == 201 and res.json()["stage"] == "WAITING_INCHARGE", res.json()
    w.approve(res.json()["id"], w.aen)
    return send(w.sk, "get", f"{MOVE}{res.json()['id']}/").json()


def test_a_pool_move_is_out_and_in_in_one_transaction_with_one_challan(org, w):
    body = moved(w)
    assert body["stage"] == "POSTED" and body["challan_no"] and body["lines"][0]["to_pool"] == "SAR"
    assert qty(w) == D(900) and qty(w, pool="SAR") == D(100)
    doc = PoolTransfer.objects.get().document
    moves = InventoryMovement.objects.filter(txn=doc.transaction)
    assert {(m.pool.code, m.qty_delta) for m in moves} == {("IMP", D(-100)), ("SAR", D(100))}
    assert doc.reference_no == body["challan_no"]


def test_with_the_incharge_step_on_the_move_waits_for_both(org, w):
    w.set("br.enforce.incharge_pool_move", True)
    pk = move(w).json()["id"]
    assert send(w.sk, "get", f"{MOVE}{pk}/").json()["stage"] == "WAITING_INCHARGE" and qty(w, pool="SAR") == D(0)
    w.approve(pk, w.incharge)
    assert qty(w, pool="SAR") == D(0)
    w.approve(pk, w.aen)
    done = send(w.sk, "get", f"{MOVE}{pk}/").json()
    assert done["stage"] == "POSTED" and done["challan_no"] and qty(w, pool="SAR") == D(100)


def test_a_waiting_move_holds_its_stock(org, w):
    first = move(w, "600").json()["id"]
    assert move(w, "600").status_code in (400, 422)  # 1000 on hand, 600 held: only 400 is free
    w.approve(first, w.aen, "REJECT", "no")  # the hold ends with the answer
    assert move(w, "600").status_code == 201


def test_a_rejected_or_cancelled_move_changes_nothing(org, w):
    a, b = move(w).json()["id"], move(w).json()["id"]
    w.approve(a, w.aen, "REJECT", "no")
    assert send(w.sk, "get", f"{MOVE}{a}/").json()["stage"] == "REJECTED"
    assert send(w.sk, "post", f"{MOVE}{b}/cancel/").json()["stage"] == "CANCELLED"
    assert qty(w) == D(1000) and qty(w, pool="SAR") == D(0)


def test_move_input_is_checked(org, w):
    assert move(w, to_pool="IMP").status_code == 400  # the same pool
    assert move(w, to_pool="ZZ").status_code == 400
    assert move(w, n="5000").status_code == 400
    assert move(w, reason="").status_code == 400
    assert qty(w) == D(1000)


def test_the_incharges_own_move_waits_for_the_aen(org, w):
    """CO-203: an In-Charge's move was posted without anybody's yes."""
    w.set("br.enforce.incharge_pool_move", True)
    res = move(w, client=client_for(w.incharge, org))
    assert res.status_code == 201 and res.json()["stage"] == "WAITING_INCHARGE"
    w.approve(res.json()["id"], w.aen)
    assert qty(w, pool="SAR") == D(100)


def test_moves_are_office_bound_and_challan_numbers_differ(org, w):
    a, b = moved(w, n="5"), moved(w, n="6")
    assert a["challan_no"] != b["challan_no"]
    other = client_for(holder(org, "SK-LKM"), org)
    assert send(other, "get", f"{MOVE}{a['id']}/").status_code == 404
    assert send(other, "get", MOVE).json()["results"] == []
    assert send(other, "post", f"{MOVE}{a['id']}/cancel/").status_code == 404


def test_with_the_incharge_step_on_the_second_approver_can_reject_a_damage_report(org, w):
    w.set("br.enforce.incharge_damage", True)
    pk = damage(w).json()["id"]
    w.approve(pk, w.incharge)
    w.approve(pk, w.aen, "REJECT", "no")  # the AEN holds no stock right: the release is posted as the writer
    got = send(w.sk, "get", f"{DMG}{pk}/").json()
    assert got["stage"] == "REJECTED" and qty(w) == D(1000) and qty(w, "DAMAGED") == D(0)


def test_only_the_writer_withdraws_a_damage_report_or_a_move(org, w):
    pk = damage(w).json()["id"]
    assert send(client_for(w.incharge, org), "post", f"{DMG}{pk}/cancel/").status_code == 403
    assert send(w.sk, "post", f"{DMG}{pk}/cancel/").json()["stage"] == "CANCELLED"


def test_a_move_may_change_the_grade_too(org, w):
    """4.6 / D-BR-064: `to_grade` moves New stock into S/H (same pool is fine when the grade differs)."""
    assert move(w, to_pool="IMP", to_grade="NEW").status_code == 400  # nothing changes
    assert move(w, to_pool="IMP", to_grade="ZZ").status_code == 400
    assert moved(w, n="100", to_pool="IMP", to_grade="SH")["lines"][0]["to_grade"] == "SH"
    assert qty(w) == D(900)


# ---------------------------------------------------------------- several items on one paper (13.7)
@pytest.fixture
def two(org, w):
    """A second item of the same store, 300 on hand."""
    other = build_store(org, name="Other item")
    other.receive(300)
    return other.item


def held(w, item, status="AVAILABLE", pool="IMP"):
    rows = InventoryBalance.objects.filter(
        warehouse=w.store.office.warehouse, item=item, status__code=status, pool__code=pool
    )
    return sum((r.on_hand for r in rows), D(0))


def test_a_damage_report_holds_several_items(org, w, two):
    rows = [
        {"item": str(i), "pool": "IMP", "grade": "NEW", "qty": q} for i, q in ((w.store.item.pk, "5"), (two.pk, "7"))
    ]
    res = send(w.sk, "post", DMG, {"office": CML, "lines": rows, "reason": "বন্যা"})
    assert res.status_code == 201, res.json()
    assert [float(x["qty"]) for x in res.json()["lines"]] == [5, 7]
    assert held(w, two, "DAMAGED") == 7 and qty(w, "DAMAGED") == 5
    w.approve(res.json()["id"], w.aen)
    assert held(w, two) == 293 and held(w, two, "DAMAGED") == 0 and qty(w) == 995


def test_a_wrong_line_keeps_the_whole_paper_back(org, w, two):
    rows = [
        {"item": str(i), "pool": "IMP", "grade": "NEW", "qty": q} for i, q in ((w.store.item.pk, "5"), (two.pk, "301"))
    ]
    assert send(w.sk, "post", DMG, {"office": CML, "lines": rows, "reason": "বন্যা"}).status_code == 400
    assert send(w.sk, "post", DMG, {"office": CML, "lines": [rows[0], rows[0]], "reason": "x"}).status_code == 400
    assert send(w.sk, "post", DMG, {"office": CML, "lines": [], "reason": "x"}).status_code == 400
    assert qty(w) == 1000 and held(w, two) == 300 and not BrDamage.objects.exists()


def test_a_move_holds_several_items_under_one_number(org, w, two):
    rows = [
        {"item": str(w.store.item.pk), "grade": "NEW", "from_pool": "IMP", "to_pool": "SAR", "qty": "10"},
        {"item": str(two.pk), "grade": "NEW", "from_pool": "IMP", "to_pool": "CON", "qty": "20"},
    ]
    res = send(w.sk, "post", MOVE, {"office": CML, "lines": rows, "reason": "ভুল ক্যাটাগরি"})
    assert res.status_code == 201, res.json()
    w.approve(res.json()["id"], w.aen)
    done = send(w.sk, "get", f"{MOVE}{res.json()['id']}/").json()
    assert done["challan_no"] and [x["to_pool"] for x in done["lines"]] == ["SAR", "CON"]
    assert qty(w, pool="SAR") == 10 and held(w, two, pool="CON") == 20 and held(w, two) == 280


def test_the_photos_of_a_damage_report_reach_the_approver_and_stay_when_it_is_corrected(org, w):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from core.files.tests.test_attachments import PNG

    pk = damage(w).json()["id"]
    form = {"owner_type": "br_store.damage", "owner_id": pk, "file": SimpleUploadedFile("broken.png", PNG)}
    away = client_for(holder(org, "SK-LKM"), org)
    assert away.post("/api/v1/attachments/", form, format="multipart").status_code == 404
    form["file"] = SimpleUploadedFile("broken.png", PNG)
    assert w.sk.post("/api/v1/attachments/", form, format="multipart").status_code == 201
    aen = client_for(w.aen, org)
    row = next(x for x in send(aen, "get", "/approvals/inbox/").json()["results"] if x["document_id"] == pk)
    assert [p["name"] for p in send(aen, "get", f"/approvals/{row['id']}/").json()["papers"]] == ["broken.png"]
    w.approve(pk, w.aen, "RETURN", "সংখ্যা ঠিক করুন")
    line = {"item": str(w.store.item.pk), "pool": "IMP", "grade": "NEW", "qty": "20"}
    again = send(w.sk, "post", f"{DMG}{pk}/submit/", {"lines": [line], "reason": "ভেঙে গেছে"}).json()
    assert again["id"] != pk and again["photos"] == 1
