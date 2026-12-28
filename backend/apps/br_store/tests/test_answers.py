"""13.1, CO-240: whatever the paper, its sender hears approve, send back and reject; and a paper that was sent back is
corrected by its writer and sent again."""

from __future__ import annotations

import pytest

from apps.br_comms.models import Delivery
from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_store import approval_notices, rulebook, services_req
from apps.br_store.tests import test_audit, test_move, test_stock_in
from apps.br_store.tests.test_direct_out import CML, World
from apps.br_transfer.tests.test_transfer import Lab
from apps.workflow.models import ApprovalInstance, InstanceStatus
from core.accounts.models import User
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db

# Direct stock out within the limit and unused returns ask nobody of their own kind yet: see CO-248, CO-249 and CO-250.
PAPERS = sorted(code for code, paper in rulebook.PAPERS.items() if paper.types)


def _world(org):
    world = World(org, build_store(org))
    world.stock(1000)
    return world


@pytest.fixture
def w(org):
    return _world(org)


# ---------------------------------------------------------------- one paper of each kind, sent
def stock_in(org, w):
    pk = test_stock_in.make(w)["id"]
    assert test_stock_in.go(w, pk, "submit").status_code == 200
    return pk, w.keeper


def direct_out(org, w):
    pk = w.create(10)["id"]
    w.go(pk, "submit")
    return pk, w.keeper


def direct_out_over(org, w):
    w.incharge_off()
    w.limit(per_issue=5)
    pk = w.create(6)["id"]
    w.go(pk, "submit")
    return pk, w.keeper


def requisition(org, w):
    from apps.br_store.services_req import _ensure_pickable

    _ensure_pickable(org, w.store.office)
    asker = holder(org, "REQ-CML")
    body = {
        "office": CML,
        "via": "APP",
        "collector": str(w.man.pk),
        "gang": str(w.gang.pk),
        "work": {
            "work_type": str(w.work.pk),
            "line_side": ["Up"],
            "km_from": "10",
            "km_to": "11",
            "description": "রেল মেরামত",
        },
        "lines": [{"item": str(w.store.item.pk), "qty": "5"}],
    }
    client = client_for(asker, org)
    pk = send(client, "post", "/requisitions/", body).json()["id"]
    assert send(client, "post", f"/requisitions/{pk}/submit/").status_code == 200
    return pk, asker


def purchase(org, w):
    lines = [{"item": str(w.store.item.pk), "pool": "IMP", "qty": "5", "est_rate": "50"}]
    pk = send(
        w.sk, "post", "/purchase-requisitions/", {"office": CML, "justification": "দরকার", "lines": lines}
    ).json()["id"]
    assert send(w.sk, "post", f"/purchase-requisitions/{pk}/submit/").status_code == 200
    return pk, w.keeper


def damage(org, w):
    return test_move.damage(w).json()["id"], w.keeper


def category_move(org, w):
    return test_move.move(w).json()["id"], w.keeper


def count(org, w):
    pk = test_audit.start(w).json()["id"]
    test_audit.count(w, pk, "990")
    assert send(w.sk, "post", f"/audits/{pk}/submit/").status_code == 200
    return pk, w.keeper


def opening(org, w):
    line = {"item": str(w.store.item.pk), "pool": "IMP", "grade": "NEW", "qty": "5", "unit_rate": "10"}
    assert send(w.sk, "put", f"/opening/{CML}/lines/", {"lines": [line]}).status_code == 200
    assert send(w.sk, "post", f"/opening/{CML}/submit/").status_code == 200
    from apps.br_items.models import OpeningSession

    return OpeningSession.objects.get().pk, w.keeper


def _ordered(org):
    lab = Lab(org)
    lab.lkm.receive(500)
    return lab, lab.made(50)["id"]


def transfer_dispatch(org, w=None):
    lab, pk = _ordered(org)
    assert lab.go(pk, "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)}).json()["stage"] == "WAITING_DISPATCH"
    return pk, lab.sk_lkm


def transfer_shortage(org, w=None):
    lab, pk = _ordered(org)
    lab.incharge_off()
    lab.go(pk, "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
    lab.go(pk, "receive", "sk_cml", {"qty_received": "40", "shortage_reason": "পথে হারিয়েছে"})
    return pk, lab.sk_cml


def return_reopen(org, w):
    from apps.br_reports.tests.test_monthly_return import BASE, run

    ret, ssae = run(w), client_for(w.incharge, org)
    assert send(ssae, "post", f"{BASE}{ret.pk}/submit/").status_code == 200
    assert send(ssae, "post", f"{BASE}{ret.pk}/reopen/", {"reason": "ভুল"}).status_code == 200
    return ret.pk, w.incharge


def reversal(org, w):
    pk, _ = damage(org, w)
    w.approve(pk, w.aen)
    res = send(w.sk, "post", "/reversals/", {"kind": "damage", "paper": pk, "reason": "ভুল"})
    assert res.status_code == 201, res.json()
    return res.json()["id"], w.keeper


MAKE = {
    f.__name__: f
    for f in (
        stock_in,
        direct_out,
        direct_out_over,
        requisition,
        purchase,
        damage,
        category_move,
        count,
        opening,
        transfer_dispatch,
        transfer_shortage,
        return_reopen,
        reversal,
    )
}


def answer(org, pk, action, comment=""):
    """The first person who is asked answers; an approval goes on until the last step."""
    while True:
        instance = ApprovalInstance.objects.filter(document_id=pk).latest("created_at")
        if instance.status != InstanceStatus.PENDING:
            return instance
        person = User.objects.get(pk=instance.waiting_on[0])
        services_req.answer_from_inbox(person, org, instance.pk, action, comment)  # what the inbox calls


def test_the_list_covers_every_kind_of_paper():
    assert sorted(MAKE) == PAPERS


@pytest.mark.parametrize(("action", "comment"), [("APPROVE", ""), ("RETURN", "ঠিক করুন"), ("REJECT", "হবে না")])
@pytest.mark.parametrize("code", PAPERS)
def test_the_sender_hears_the_answer(org, code, action, comment, django_capture_on_commit_callbacks):
    approval_notices.connect()  # another test may have cleared the bus
    pk, sender = MAKE[code](org, None if code.startswith("transfer") else _world(org))
    before = set(Delivery.objects.filter(recipient=sender, channel="IN_APP").values_list("pk", flat=True))
    with django_capture_on_commit_callbacks(execute=True):
        answer(org, pk, action, comment)
    said = Delivery.objects.filter(recipient=sender, channel="IN_APP").exclude(pk__in=before)
    if code == "direct_out" and action == "APPROVE":  # the next word comes when it is ready or posted
        said = said or Delivery.objects.filter(event_code__startswith="br.direct_out")
    assert said, f"{code}: {action} told nobody"
    if comment:
        assert any(comment in d.body for d in said), [d.body for d in said]


# ---------------------------------------------------------------- sent back, corrected, sent again
def test_a_damage_report_is_corrected_and_sent_again(org, w):
    pk, _ = damage(org, w)
    answer(org, pk, "RETURN", "২০টি মাত্র")
    back = send(w.sk, "get", f"/damage/{pk}/").json()
    assert back["stage"] == "SENT_BACK" and back["note"] == "২০টি মাত্র" and back["mine"]
    assert test_move.qty(w, "DAMAGED") == 50  # nobody can issue it meanwhile
    body = {"item": str(w.store.item.pk), "pool": "IMP", "grade": "NEW", "qty": "20", "reason": "ভেঙে গেছে"}
    ssae = client_for(w.incharge, org)
    assert send(ssae, "post", f"/damage/{pk}/submit/", body).status_code == 403  # only its writer
    assert send(client_for(holder(org, "SK-LKM"), org), "post", f"/damage/{pk}/submit/", body).status_code == 404
    again = send(w.sk, "post", f"/damage/{pk}/submit/", body)
    assert again.status_code == 200 and again.json()["stage"] == "WAITING", again.json()
    assert test_move.qty(w, "DAMAGED") == 20 and test_move.qty(w) == 980
    answer(org, again.json()["id"], "APPROVE")
    assert test_move.qty(w, "DAMAGED") == 0 and test_move.qty(w) == 980
    assert send(w.sk, "post", f"/damage/{again.json()['id']}/submit/", body).status_code == 409


def test_a_category_move_is_corrected_and_sent_again(org, w):
    pk, _ = category_move(org, w)
    answer(org, pk, "RETURN", "SAR নয়")
    body = {
        "item": str(w.store.item.pk),
        "grade": "NEW",
        "from_pool": "IMP",
        "to_pool": "CON",
        "qty": "1000",
        "reason": "ঠিক করা হলো",
    }
    ssae = client_for(w.incharge, org)
    assert send(ssae, "post", f"/pool-moves/{pk}/submit/", body).status_code == 403
    again = send(w.sk, "post", f"/pool-moves/{pk}/submit/", body)  # its own hold does not stand in its way
    assert again.status_code == 200 and again.json()["stage"] == "WAITING_INCHARGE", again.json()
    answer(org, pk, "APPROVE")
    done = send(w.sk, "get", f"/pool-moves/{pk}/").json()
    assert done["stage"] == "POSTED" and done["to_pool"] == "CON" and test_move.qty(w, pool="CON") == 1000


@pytest.mark.parametrize(("make", "url"), [(damage, "damage"), (category_move, "pool-moves")])
def test_a_paper_that_was_sent_back_can_be_cancelled(org, w, make, url):
    pk, _ = make(org, w)
    answer(org, pk, "RETURN", "না")
    assert send(w.sk, "post", f"/{url}/{pk}/cancel/").json()["stage"] == "CANCELLED"
    assert test_move.qty(w) == 1000


def test_a_count_is_corrected_and_sent_again(org, w):
    pk, _ = count(org, w)
    answer(org, pk, "RETURN", "আবার গুনুন")
    sheet = send(w.sk, "get", f"/audits/{pk}/").json()
    assert sheet["stage"] == "SENT_BACK" and sheet["note"] == "আবার গুনুন"
    assert test_audit.start(w).status_code == 400  # it is still the open count of the store
    assert test_audit.count(w, pk, "995").status_code == 200
    assert send(w.sk, "post", f"/audits/{pk}/submit/").json()["stage"] == "WAITING"
    answer(org, pk, "APPROVE")
    assert test_audit.on_hand(w) == 995


@pytest.mark.parametrize("make", [stock_in, direct_out, direct_out_over, requisition, purchase, opening])
def test_the_other_papers_go_back_to_their_writer_as_a_draft(org, w, make):
    pk, sender = make(org, w)
    answer(org, pk, "RETURN", "ঠিক করুন")
    path = {
        "stock_in": f"/stock-in/{pk}/submit/",
        "direct_out": f"/direct-out/{pk}/submit/",
        "direct_out_over": f"/direct-out/{pk}/submit/",
        "requisition": f"/requisitions/{pk}/submit/",
        "purchase": f"/purchase-requisitions/{pk}/submit/",
        "opening": f"/opening/{CML}/submit/",
    }[make.__name__]
    again = send(client_for(sender, org), "post", path)
    assert again.status_code == 200, again.json()
    assert ApprovalInstance.objects.filter(document_id=pk, status=InstanceStatus.PENDING).count() == 1
