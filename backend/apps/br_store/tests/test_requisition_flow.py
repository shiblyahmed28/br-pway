# ruff: noqa: E501
"""13.4: a requisition from the request to the stock out. The SSAE's approval can be switched off (BUG-202), lines within
the limit never wait for the others, the SSAE's code lets the goods go (the same function as a direct stock out), and the
status line says how far it is."""

from __future__ import annotations

import uuid
from decimal import Decimal as D

import pytest

from apps.br_comms.models import Delivery
from apps.br_items.tests.world import build_store
from apps.br_org.models import Employee
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import person
from apps.br_store import rulebook, services_code, services_out, services_req
from apps.br_store.models import BrReqInfo, BrReqIssue
from apps.br_store.tests.test_limits import asker
from apps.br_store.tests.test_requisitions import (
    R,
    approved,
    ask,
    codes,
    hand_out,
    make,
    on_hand,
    sent,
    step,
    w,  # noqa: F401  (fixture)
)
from apps.inventory.models import InventoryBalance, StockGrade
from apps.workflow.models import Requisition
from core.accounts.models import User
from core.common.exceptions import PermissionDeniedError
from core.organizations.tests.fixtures import client_for
from core.rbac.models import Role, RoleAssignment
from core.rbac.tests.helpers import give

pytestmark = pytest.mark.django_db

SWITCH = "br.enforce.incharge_req_issue"
WHOSE = "br.otp.direct_out_recipient"


@pytest.fixture
def s(org, w):  # noqa: F811
    """A mate asks; the store has one SSAE; the item may be drawn 20 at a time, a second item without a limit."""
    asker(w)
    RoleAssignment.objects.filter(role__code="SSAE-CML").exclude(user=w.incharge).update(is_active=False)
    w.limit(20, post="MATE")
    second = build_store(org, name="Other item")
    second.receive(500)
    w.other = second.item
    w.aec = client_for(w.aen, org)
    return w


def two(world, over="50", within="5", client=None, **more):
    """One line above the limit and one within, sent."""
    lines = [{"item": str(world.store.item.pk), "qty": over}, {"item": str(world.other.pk), "qty": within}]
    pk = make(world, client, lines=lines, **more)["id"]
    res = step(client or world.rc, pk, "submit")
    assert res.status_code == 200, res.json()
    return pk


def read(client, pk):
    res = send(client, "get", f"{R}{pk}/")
    assert res.status_code == 200, res.json()
    return res.json()


def line_of(doc):
    return [(x["key"], x["state"]) for x in doc["status"]]


# ---------------------------------------------------------------- BUG-202: the switch
@pytest.mark.setting("br.enforce.incharge_req_issue")
def test_the_approval_of_the_ssae_can_be_switched_off(org, s):
    waits = sent(s, "20")
    assert read(s.rc, waits)["state"] == "PENDING_APPROVAL"
    s.set(SWITCH, False)
    straight = read(s.rc, sent(s, "20"))
    assert straight["state"] == "APPROVED" and line_of(straight)[:2] == [("sent", "done"), ("ready", "now")]
    assert read(s.rc, waits)["state"] == "PENDING_APPROVAL"  # it keeps the rule it was sent with
    assert not Delivery.objects.filter(event_code="br.req.approved").exists()  # nobody approved it
    hand_out(s, straight["id"])
    s.set(SWITCH, True)
    assert read(s.rc, sent(s, "20"))["state"] == "PENDING_APPROVAL"


@pytest.mark.setting("br.enforce.incharge_req_issue")
def test_switched_off_only_the_line_above_the_limit_goes_to_the_aen(org, s):
    s.set(SWITCH, False)
    waits = read(s.rc, two(s))
    assert waits["state"] == "PENDING_APPROVAL" and [x["item"] for x in waits["lines"]] == [str(s.store.item.pk)]
    assert [x["key"] for x in waits["status"] if x["state"] == "now"] == ["above"]
    assert "incharge" not in [x["key"] for x in waits["status"]]
    (rest,) = waits["split"]
    assert rest["state"] == "APPROVED"
    assert [x["item"] for x in read(s.rc, rest["id"])["lines"]] == [str(s.other.pk)]
    assert step(s.ic, waits["id"], "approve").status_code in (403, 404)  # not a question for the SSAE
    assert step(s.aec, waits["id"], "approve").json()["state"] == "APPROVED"
    alone = read(s.rc, sent(s, "50"))  # nothing else on it: no second requisition
    assert alone["state"] == "PENDING_APPROVAL" and alone["split"] == []


@pytest.mark.setting("br.enforce.incharge_req_issue")
def test_what_the_ssae_wrote_is_still_approved_by_the_aen(org, s):
    s.set(SWITCH, False)
    pk = make(s, s.ic, via="OFFICE", requester=str(s.man.pk), qty="5")["id"]
    assert step(s.ic, pk, "submit").json()["state"] == "PENDING_APPROVAL"
    assert step(s.aec, pk, "approve").json()["state"] == "APPROVED"


@pytest.mark.parametrize("off", [False, True])
@pytest.mark.parametrize("by_ssae", [False, True])
def test_the_rule_book_for_a_requisition(org, s, off, by_ssae):
    s.set(SWITCH, not off)
    found = [x.resolver for x in rulebook.steps("requisition", s.store.office, by_incharge=by_ssae)]
    assert found == (["sub_division"] if by_ssae else [] if off else ["office_in_charge"])
    above = rulebook.steps("requisition", s.store.office, by_incharge=by_ssae, over=["sub_division"])
    assert [x.resolver for x in above] == ["sub_division"]


# ---------------------------------------------------------------- one line above, one within
def test_the_line_within_the_limit_is_issued_while_the_other_waits(org, s):
    pk = two(s)
    waits = step(s.ic, pk, "approve", comment="ঠিক আছে").json()
    assert waits["state"] == "PENDING_APPROVAL" and len(waits["lines"]) == 1
    (rest,) = waits["split"]
    done = hand_out(s, rest["id"])
    assert (
        done["state"] == "COMPLETED"
        and done["lines"][0]["item"] == str(s.other.pk)
        and float(done["lines"][0]["issued"]) == 5
    )
    assert done["split"] == [{"id": pk, "number": waits["number"], "state": "PENDING_APPROVAL"}]
    assert read(s.rc, pk)["state"] == "PENDING_APPROVAL"  # still waits
    first, second = Requisition.objects.get(pk=pk), Requisition.objects.get(pk=rest["id"])
    assert (first.requester, first.submitted_at) == (second.requester, second.submitted_at)
    told = Delivery.objects.filter(event_code="br.req.approved", recipient=s.req)
    assert told.exists()
    # the same person answered both, and both say so
    assert read(s.rc, pk)["status"][1]["result"] == "passed_on" and done["status"][1]["result"] == "approved"
    assert done["status"][1]["reason"] == "ঠিক আছে" and done["status"][1]["by_en"]
    assert step(s.aec, pk, "approve").json()["state"] == "APPROVED"
    assert Requisition.objects.count() == 2  # the AEN's answer splits nothing more


def test_the_ssae_cuts_the_line_to_the_limit_and_everything_goes_on_together(org, s):
    pk = two(s)
    done = step(s.ic, pk, "approve", quantities={"1": "20"}).json()
    assert done["state"] == "APPROVED" and len(done["lines"]) == 2 and done["split"] == []


def test_a_line_the_ssae_set_to_nothing_is_not_split_off(org, s):
    pk = two(s)
    waits = step(s.ic, pk, "approve", quantities={"2": "0"}).json()
    assert waits["state"] == "PENDING_APPROVAL" and waits["split"] == [] and len(waits["lines"]) == 2


def test_a_split_paper_keeps_the_work_and_the_people(org, s):
    pk = two(s)
    step(s.ic, pk, "approve")
    first = BrReqInfo.objects.get(requisition=pk)
    (rest,) = first.split_into.all()
    for name in ("office", "via", "gang", "work_type", "km_from", "km_to", "work_desc_bn", "collector", "created_by"):
        assert getattr(rest, name) == getattr(first, name), name


def test_nobody_else_can_split_and_a_whole_paper_is_not_split(org, s):
    from apps.workflow.services import requisitions
    from core.common.exceptions import InvalidState

    pk = uuid.UUID(two(s))
    every = list(Requisition.objects.get(pk=pk).lines.values_list("pk", flat=True))
    for lines in ([], every):
        with pytest.raises(InvalidState):
            requisitions.split_off(s.incharge, org, pk, lines)
    step(s.ic, pk, "approve", quantities={"1": "20"})
    with pytest.raises(InvalidState):  # decided already
        requisitions.split_off(s.incharge, org, pk, every[:1])


# ---------------------------------------------------------------- ready, the code, the stock out
def test_the_code_goes_to_the_ssae_and_says_what_it_confirms(org, s):
    pk = approved(s)
    step(s.sk, pk, "ready")
    asked = ask(s, pk)
    assert list(asked["challenges"]) == ["incharge"]
    info = BrReqInfo.objects.get(requisition=pk)
    assert info.otp_challenges["person"] == str(s.incharge.pk)
    from django.core import mail

    text = mail.outbox[-1].body
    assert s.store.item.name_bn in text and "স্টোর কিপারকে বলুন" in text and "কাউকে জানাবেন না" not in text
    assert Delivery.objects.filter(event_code="br.direct_out.code_sent", recipient=s.incharge).exists()


def test_a_wrong_code_or_none_moves_nothing(org, s):
    pk = approved(s)
    assert step(s.sk, pk, "otp").status_code == 409 and step(s.sk, pk, "confirm").status_code == 409  # not ready yet
    step(s.sk, pk, "ready")
    none = step(s.sk, pk, "confirm")
    assert none.status_code == 400 and none.json()["error"]["details"][0]["code"] == "otp_required"
    asked = ask(s, pk)
    wrong = step(s.sk, pk, "confirm", codes=codes(asked, "000000"))
    assert wrong.status_code == 400 and wrong.json()["error"]["details"][0]["code"] == "otp_invalid"
    assert on_hand(s) == D(2000) and not BrReqIssue.objects.exists()
    assert step(s.sk, pk, "confirm", codes=codes(asked)).status_code == 200
    assert step(s.sk, pk, "confirm", codes=codes(asked)).status_code == 409  # a double click: one stock out
    assert BrReqIssue.objects.count() == 1 and on_hand(s) == D(2000 - 12)


def test_both_kinds_of_stock_out_ask_with_the_same_function(org, s, monkeypatch):
    seen = []
    real = services_code.check

    def check(actor, paper, given):
        seen.append(paper.purpose)
        return real(actor, paper, given)

    monkeypatch.setattr(services_code, "check", check)
    hand_out(s, approved(s))
    s.finish(direct(s, 5))
    assert seen == ["REQ_COLLECT", "DIRECT_OUT"]
    assert services_out.in_charge is services_code.in_charge


def direct(world, qty):
    pk = world.create(qty)["id"]
    assert world.go(pk, "submit").json()["stage"] == "READY"
    return pk


def test_ready_again_with_another_quantity_makes_the_old_code_worthless(org, s):
    pk = approved(s, ask="20")
    step(s.sk, pk, "ready", quantities={"1": "5"})
    old = ask(s, pk)
    from apps.br_comms.tests.helpers import last_code

    code = last_code()
    now = step(s.sk, pk, "ready", quantities={"1": "8"}).json()["ready"]["quantities"]
    assert {n: D(q) for n, q in now.items()} == {"1": 8}
    late = step(s.sk, pk, "confirm", codes=codes(old, code))
    assert late.status_code == 400 and late.json()["error"]["details"][0]["code"] == "otp_required"
    told = Delivery.objects.filter(event_code="br.req.ready", recipient=s.req, channel="IN_APP")
    assert told.count() <= 1  # not told twice


@pytest.mark.setting("br.otp.direct_out_recipient")
def test_the_setting_says_whose_code_as_for_a_direct_stock_out(org, s):
    s.set(WHOSE, "both")
    pk = approved(s)
    step(s.sk, pk, "ready")
    assert sorted(ask(s, pk)["challenges"]) == ["incharge", "receiver"]
    s.set(WHOSE, "issuer")
    assert list(ask(s, pk)["challenges"]) == ["issuer"]
    s.set(WHOSE, "incharge")
    assert list(ask(s, pk)["challenges"]) == ["incharge"]


@pytest.mark.setting("br.otp.req_collect_enabled")
def test_with_the_code_switched_off_the_keeper_confirms_alone(org, s):
    on = approved(s)
    step(s.sk, on, "ready")
    assert step(s.sk, on, "confirm").status_code == 400
    s.set("br.otp.req_collect_enabled", False)
    assert step(s.sk, on, "otp").json()["otp"] == {"otp_required": False}
    done = step(s.sk, on, "confirm").json()
    assert done["state"] == "COMPLETED" and BrReqIssue.objects.get().confirmed_by is None


def test_not_my_instruction_puts_the_items_back(org, s):
    pk = approved(s)
    assert step(s.ic, pk, "deny").status_code == 409  # nothing is ready
    step(s.sk, pk, "ready")
    assert step(s.aec, pk, "deny").status_code in (403, 404)
    back = step(s.ic, pk, "deny").json()
    assert back["ready"] is None and back["state"] == "APPROVED" and on_hand(s) == D(2000)
    assert Delivery.objects.filter(event_code="br.direct_out.denied", recipient=s.keeper).exists()
    hand_out(s, pk)  # it can be put ready again


def test_a_cancelled_requisition_is_not_ready_any_more(org, s):
    pk = approved(s)
    step(s.sk, pk, "ready")
    assert step(s.rc, pk, "cancel").json()["state"] == "CANCELLED"
    assert BrReqInfo.objects.get(requisition=pk).ready_at is None
    assert step(s.sk, pk, "confirm").status_code == 409
    assert line_of(read(s.rc, pk))[-1] == ("cancelled", "stopped")


def test_the_stock_out_of_the_past_is_for_the_demo_only(org, s, settings):
    pk = uuid.UUID(approved(s))
    settings.BR_DEMO_MODE = False
    with pytest.raises(PermissionDeniedError):
        services_req.issue_of_the_past(s.keeper, org, pk)
    settings.BR_DEMO_MODE = True
    assert services_req.issue_of_the_past(s.keeper, org, pk).challan_no


# ---------------------------------------------------------------- the status line, the figures, the scope
def test_the_status_line_from_sent_to_issued(org, s):
    doc = make(s, qty="20")
    assert read(s.rc, doc["id"])["status"] == []  # not sent
    pk = doc["id"]
    step(s.rc, pk, "submit")
    assert line_of(read(s.rc, pk)) == [("sent", "done"), ("incharge", "now"), ("ready", "next"), ("issued", "next")]
    step(s.ic, pk, "approve", quantities={"1": "12"}, comment="কম দিলাম")
    seen = read(s.rc, pk)["status"]
    assert seen[1]["state"] == "done" and seen[1]["reason"] == "কম দিলাম" and seen[1]["at"]
    ssae = Employee.objects.filter(user=s.incharge).first()
    assert seen[1]["by_en"] == (ssae.name_en if ssae else User.objects.get(pk=s.incharge.pk).display_name)
    step(s.sk, pk, "ready", quantities={"1": "5"})
    assert line_of(read(s.rc, pk))[2:] == [("ready", "done"), ("issued", "now")]
    step(s.sk, pk, "confirm", codes=codes(ask(s, pk)))
    part = read(s.rc, pk)["status"]
    assert [(x["key"], x["state"]) for x in part[2:]] == [("ready", "now"), ("issued", "part")] and part[3][
        "challan_no"
    ]
    hand_out(s, pk)
    assert line_of(read(s.rc, pk)) == [("sent", "done"), ("incharge", "done"), ("ready", "done"), ("issued", "done")]


def test_the_status_line_when_it_is_sent_back_refused_or_above_the_limit(org, s):
    pk = sent(s, "50")
    step(s.ic, pk, "approve")
    assert line_of(read(s.rc, pk))[:3] == [("sent", "done"), ("incharge", "done"), ("above", "now")]
    step(s.aec, pk, "send-back", comment="কেন এত?")
    back = read(s.rc, pk)["status"]
    assert back[-1]["key"] == "above" and back[-1]["state"] == "stopped" and back[-1]["reason"] == "কেন এত?"
    step(s.rc, pk, "submit")
    assert line_of(read(s.rc, pk))[:2] == [("sent", "done"), ("incharge", "now")]  # only the last round
    step(s.ic, pk, "reject", comment="না")
    assert line_of(read(s.rc, pk)) == [("sent", "done"), ("incharge", "stopped")]


def test_what_the_ssae_handed_up_waits_for_the_aen_on_the_line(org, s):
    pk = sent(s)
    assert step(s.ic, pk, "forward", to=str(s.aen.pk), comment="please").status_code == 200
    assert line_of(read(s.rc, pk))[1] == ("above", "now")
    assert step(s.aec, pk, "approve").status_code == 200
    assert [x["key"] for x in read(s.rc, pk)["status"]] == ["sent", "above", "ready", "issued"]


@pytest.mark.setting("br.mobile.show_qty")
def test_the_requester_sees_a_word_and_the_exact_stock_only_by_the_setting(org, s):
    pk = sent(s)
    line = read(s.rc, pk)["lines"][0]
    assert line["free"] is None and line["short_qty"] is None and line["level"] == "IN"
    s.set("br.mobile.show_qty", True)
    assert float(read(s.rc, pk)["lines"][0]["free"]) == 2000
    s.set("br.mobile.show_qty", False)
    assert read(s.rc, pk)["lines"][0]["free"] is None


def test_unserviceable_stock_is_not_in_the_figure_and_not_handed_out(org, s):
    """CO-246: 883 new and 7 unserviceable read as 890."""
    row = InventoryBalance.objects.get(warehouse=s.store.office.warehouse, item=s.store.item, status__code="AVAILABLE")
    scrap = StockGrade.objects.for_org(org).get(code="US")
    row.grade = scrap
    row.save()
    pk = sent(s)
    line = read(s.ic, pk)["lines"][0]
    assert float(line["free"]) == 0 and line["level"] == "OUT"
    s.stock(30)
    assert float(read(s.ic, pk)["lines"][0]["free"]) == 30
    step(s.ic, pk, "approve")
    hand_out(s, pk)
    row.refresh_from_db()
    assert row.on_hand == 2000  # the scrap was left alone


def test_a_requester_never_sees_the_requisitions_of_somebody_else(org, s):
    pk = two(s)
    step(s.ic, pk, "approve")
    rest = str(BrReqInfo.objects.get(split_from__requisition=pk).requisition_id)
    someone = person("another-mate")  # of the same store
    give(someone, org, Role.objects.get(organization=org, code="REQ-CML"))
    stranger = client_for(someone, org)
    assert (
        send(stranger, "get", R).json()["results"] == [] and send(stranger, "get", R + "?mine=1").json()["count"] == 0
    )
    for one in (pk, rest):
        assert send(stranger, "get", f"{R}{one}/").status_code == 404
        for name in ("submit", "cancel"):
            assert step(stranger, one, name).status_code == 404, name
        assert step(stranger, one, "ready").status_code == 403
    assert {x["id"] for x in send(s.rc, "get", R).json()["results"]} == {pk, rest}


def test_the_old_ways_out_are_gone(org, s):
    pk = approved(s)
    for name in ("issue", "collect-code", "collect"):
        assert step(s.sk, pk, name).status_code == 404, name
    core = s.sk.post(f"/api/v1/requisitions/{pk}/issue/", {}, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert core.status_code in (403, 404) and on_hand(s) == D(2000)
