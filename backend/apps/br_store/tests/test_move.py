"""4.6: damage write-off with approval (stock blocked until approved) and the move between pools with a challan."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_store import services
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


def damage(w, n="50", client=None, **more):
    return send(
        client or w.sk,
        "post",
        DMG,
        {
            "office": CML,
            "item": str(w.store.item.pk),
            "pool": "IMP",
            "grade": "NEW",
            "qty": n,
            "reason": "ভেঙে গেছে",
            **more,
        },
    )


def move(w, n="100", **more):
    body = {
        "office": CML,
        "item": str(w.store.item.pk),
        "grade": "NEW",
        "from_pool": "IMP",
        "to_pool": "SAR",
        "qty": n,
        "reason": "ক্যাটাগরি বদল",
        **more,
    }
    return send(w.sk, "post", MOVE, body)


# ---------------------------------------------------------------- damage
def test_a_damage_report_blocks_the_stock_and_approval_writes_it_off(org, w):
    res = damage(w)
    assert res.status_code == 201 and res.json()["stage"] == "WAITING"
    assert qty(w) == D(950) and qty(w, "DAMAGED") == D(50)  # blocked: nobody can issue it
    pk = res.json()["id"]
    w.approve(pk, w.incharge)
    assert BrDamage.objects.get().stage == "WAITING"  # the chain has a second step
    w.approve(pk, w.aen)
    done = send(w.sk, "get", f"{DMG}{pk}/").json()
    assert done["stage"] == "WRITTEN_OFF" and qty(w, "DAMAGED") == D(0) and qty(w) == D(950)
    assert BrDamage.objects.get().writeoff is not None


def test_a_damage_report_of_the_incharge_goes_straight_to_the_sub_division(org, w):
    """Chrome walk 6: it was refused, as nobody else could give the In-Charge step (D-BR-088)."""
    from core.audit.models import AuditLog

    w.set("br.enforce.incharge_damage", True)
    res = damage(w, client=client_for(w.incharge, org))
    assert res.status_code == 201, res.json()
    assert qty(w, "DAMAGED") == 50
    assert AuditLog.objects.filter(action__endswith="damage.incharge_step_skipped").count() == 1
    w.approve(res.json()["id"], w.aen)
    assert qty(w, "DAMAGED") == 0


def test_a_rejected_damage_report_gives_the_stock_back(org, w):
    pk = damage(w).json()["id"]
    w.approve(pk, w.incharge, "REJECT", "not damaged")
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
def test_a_pool_move_is_out_and_in_in_one_transaction_with_one_challan(org, w):
    services.save_override(w.admin, org, w.store.office, "pool_move", incharge=False, inspection=None)
    res = move(w)
    assert res.status_code == 201, res.json()
    body = res.json()
    assert body["stage"] == "POSTED" and body["challan_no"] and body["to_pool"] == "SAR"
    assert qty(w) == D(900) and qty(w, pool="SAR") == D(100)
    doc = PoolTransfer.objects.get().document
    moves = InventoryMovement.objects.filter(txn=doc.transaction)
    assert {(m.pool.code, m.qty_delta) for m in moves} == {("IMP", D(-100)), ("SAR", D(100))}
    assert doc.reference_no == body["challan_no"]


def test_with_the_incharge_step_on_the_move_waits_then_posts(org, w):
    w.set("br.enforce.incharge_pool_move", True)
    pk = move(w).json()["id"]
    assert send(w.sk, "get", f"{MOVE}{pk}/").json()["stage"] == "WAITING_INCHARGE" and qty(w, pool="SAR") == D(0)
    w.approve(pk, w.incharge)
    done = send(w.sk, "get", f"{MOVE}{pk}/").json()
    assert done["stage"] == "POSTED" and done["challan_no"] and qty(w, pool="SAR") == D(100)


def test_a_move_waiting_for_the_incharge_holds_its_stock(org, w):
    w.set("br.enforce.incharge_pool_move", True)
    first = move(w, "600").json()["id"]
    assert move(w, "600").status_code in (400, 422)  # 1000 on hand, 600 held: only 400 is free
    w.approve(first, w.incharge, "REJECT", "no")  # the hold ends with the answer
    assert move(w, "600").status_code == 201


def test_a_rejected_or_cancelled_move_changes_nothing(org, w):
    w.set("br.enforce.incharge_pool_move", True)
    a, b = move(w).json()["id"], move(w).json()["id"]
    w.approve(a, w.incharge, "REJECT", "no")
    assert send(w.sk, "get", f"{MOVE}{a}/").json()["stage"] == "REJECTED"
    assert send(w.sk, "post", f"{MOVE}{b}/cancel/").json()["stage"] == "CANCELLED"
    assert qty(w) == D(1000) and qty(w, pool="SAR") == D(0)


def test_move_input_is_checked(org, w):
    services.save_override(w.admin, org, w.store.office, "pool_move", incharge=False, inspection=None)
    assert move(w, to_pool="IMP").status_code == 400  # the same pool
    assert move(w, to_pool="ZZ").status_code == 400
    assert move(w, n="5000").status_code == 400
    assert move(w, reason="").status_code == 400
    assert qty(w) == D(1000)


def test_the_incharge_moving_stock_needs_no_second_approval(org, w):
    w.set("br.enforce.incharge_pool_move", True)
    both = client_for(holder(org, "SSAE-CML", "SK-CML"), org)
    res = send(
        both,
        "post",
        MOVE,
        {
            "office": CML,
            "item": str(w.store.item.pk),
            "grade": "NEW",
            "from_pool": "IMP",
            "to_pool": "SAR",
            "qty": "10",
            "reason": "x",
        },
    )
    assert res.json()["stage"] == "POSTED"


def test_moves_are_office_bound_and_challan_numbers_differ(org, w):
    services.save_override(w.admin, org, w.store.office, "pool_move", incharge=False, inspection=None)
    a, b = move(w, "5").json(), move(w, "6").json()
    assert a["challan_no"] != b["challan_no"]
    other = client_for(holder(org, "SK-LKM"), org)
    assert send(other, "get", f"{MOVE}{a['id']}/").status_code == 404
    assert send(other, "get", MOVE).json()["results"] == []
    assert send(other, "post", f"{MOVE}{a['id']}/cancel/").status_code == 404


@pytest.mark.parametrize("action", ["REJECT", "RETURN"])
def test_the_second_approver_can_reject_or_send_back_a_damage_report(org, w, action):
    pk = damage(w).json()["id"]
    w.approve(pk, w.incharge)
    w.approve(pk, w.aen, action, "no")  # the AEN holds no stock right: the release is posted as the writer
    got = send(w.sk, "get", f"{DMG}{pk}/").json()
    assert got["stage"] == "REJECTED" and qty(w) == D(1000) and qty(w, "DAMAGED") == D(0)


def test_only_the_writer_withdraws_a_damage_report_or_a_move(org, w):
    pk = damage(w).json()["id"]
    assert send(client_for(w.incharge, org), "post", f"{DMG}{pk}/cancel/").status_code == 403
    assert send(w.sk, "post", f"{DMG}{pk}/cancel/").json()["stage"] == "CANCELLED"


def test_a_move_may_change_the_grade_too(org, w):
    """4.6 / D-BR-064: `to_grade` moves New stock into S/H (same pool is fine when the grade differs)."""
    services.save_override(w.admin, org, w.store.office, "pool_move", incharge=False, inspection=None)
    assert move(w, to_pool="IMP", to_grade="NEW").status_code == 400  # nothing changes
    assert move(w, to_pool="IMP", to_grade="ZZ").status_code == 400
    res = move(w, n="100", to_pool="IMP", to_grade="SH")
    assert res.status_code in (200, 201), res.content
    assert qty(w) == D(900)
