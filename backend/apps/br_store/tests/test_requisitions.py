# ruff: noqa: E501
"""4.5: requisitions (office and app), partial approve and issue, forward, return of unused items, the scope
(the steps of 13.4 are in test_requisition_flow). Core owns the requisition, its approval and the issue; these tests prove the BR layer on top.
"""

from __future__ import annotations

import uuid
from decimal import Decimal as D
from typing import Any

import pytest
from django.core import mail

from apps.br_comms.models import Delivery
from apps.br_comms.tests.helpers import last_code
from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import error_code, send
from apps.br_org.tests.test_scope import holder
from apps.br_store.models import BrReqInfo, BrReqIssue, BrReturn
from apps.br_store.tests.test_direct_out import CML, World
from apps.inventory.models import InventoryBalance
from apps.workflow.models import RequisitionState
from core.common.digits import bangla_digits
from core.organizations.tests.fixtures import client_for
from core.settings_registry import selectors as settings_selectors
from core.settings_registry import services as settings_services

pytestmark = pytest.mark.django_db

R = "/requisitions/"


class ReqWorld(World):
    req: Any
    rc: Any
    ic: Any


@pytest.fixture
def w(org):
    world = ReqWorld(org, build_store(org))
    from apps.warehouses.models import Location
    from apps.warehouses.services import update_location

    for place in Location.objects.filter(warehouse=world.store.office.warehouse, is_virtual=False):
        update_location(None, place, {"is_pickable": True})  # the test store receives into its first place
    world.stock(2000)
    world.req = holder(org, "REQ-CML")
    world.req.email = "req@example.test"
    world.req.save()
    world.rc = client_for(world.req, org)
    world.ic = client_for(world.incharge, org)
    settings_services.set_value(world.admin, "workflow.allow_delegation", True, organization=org)
    settings_selectors.bump_version()
    return world


def body(w, qty="20", **more):
    return {
        "office": CML, "via": "APP", "collector": str(w.man.pk), "gang": str(w.gang.pk),
        "work": {"work_type": str(w.work.pk), "line_side": ["Up"], "km_from": "10", "km_to": "11", "description": "রেল মেরামত"},
        "lines": [{"item": str(w.store.item.pk), "qty": qty}], **more,
    }  # fmt: skip


def make(w, client=None, **kw):
    res = send(client or w.rc, "post", R, body(w, **kw))
    assert res.status_code == 201, res.json()
    return res.json()


def step(client, pk, name, **data):
    return send(client, "post", f"{R}{pk}/{name}/", data or None)


def sent(w, qty="20"):
    doc = make(w, qty=qty)
    assert step(w.rc, doc["id"], "submit").status_code == 200
    return doc["id"]


def approved(w, qty="20", ask="12"):
    pk = sent(w, qty)
    res = step(w.ic, pk, "approve", quantities={"1": ask})
    assert res.status_code == 200, res.json()
    return pk


def codes(asked, code=None, role="incharge"):
    return {role: {"challenge_id": asked["challenges"][role]["challenge_id"], "code": code or last_code()}}


def ask(w, pk):
    """The keeper asks for the code."""
    from django.core.cache import cache

    cache.clear()  # the minute between two codes
    mail.outbox.clear()
    res = step(w.sk, pk, "otp")
    assert res.status_code == 200, res.json()
    return res.json()["otp"]


def hand_out(w, pk, **quantities):
    """Put ready (all, or `quantities` by line number), then the code of the In-Charge: the stock goes out."""
    res = step(w.sk, pk, "ready", **({"quantities": quantities} if quantities else {}))
    assert res.status_code == 200, res.json()
    done = step(w.sk, pk, "confirm", codes=codes(ask(w, pk)))
    assert done.status_code == 200, done.json()
    return done.json()


def on_hand(w, status="AVAILABLE"):
    return sum(
        (
            b.on_hand
            for b in InventoryBalance.objects.filter(
                warehouse=w.store.office.warehouse, item=w.store.item, status__code=status
            )
        ),
        D(0),
    )


# ---------------------------------------------------------------- the whole path
def test_steps_of_the_same_moment_keep_their_order(org, w):
    """BUG-213: the demo data writes and sends a requisition in one moment, and "sent" was shown before "written"."""
    from django.db import connection

    pk = sent(w, "20")
    step(w.ic, pk, "approve")
    with connection.cursor() as cur:  # the log refuses changes; only this test's own rows get one time, newest first
        cur.execute("ALTER TABLE audit_auditlog DISABLE TRIGGER USER")
        cur.execute("SELECT id FROM audit_auditlog WHERE object_id = %s ORDER BY id DESC", [pk])
        for (row,) in cur.fetchall():
            cur.execute("UPDATE audit_auditlog SET at = '2026-12-25T04:00:00Z' WHERE id = %s", [row])
        cur.execute("ALTER TABLE audit_auditlog ENABLE TRIGGER USER")
    steps = send(w.ic, "get", f"{R}{pk}/").json()["timeline"]
    assert len({x["at"] for x in steps}) == 1
    assert [x["action"] for x in steps] == ["created", "submitted", "approved"]


def test_requester_asks_20_incharge_approves_12_the_code_lets_them_go_and_2_come_back(org, w):
    pk = sent(w, "20")
    assert BrReqInfo.objects.get(requisition_id=pk).via == "APP"
    waiting = send(w.ic, "get", "/approvals/inbox/").json()["results"][0]  # who asks for what, not just the number
    assert w.store.item.code in waiting["detail_en"] and "20" in waiting["detail_en"] and "২০" in waiting["detail_bn"]
    done = step(w.ic, pk, "approve", quantities={"1": "12"}).json()
    assert done["state"] == "APPROVED" and float(done["lines"][0]["approved"]) == 12
    assert [x["action"] for x in done["timeline"]] == ["created", "submitted", "approved"]  # core's own rows left out
    ready = step(w.sk, pk, "ready").json()
    assert ready["state"] == "APPROVED" and ready["handing"] == "READY" and on_hand(w) == D(2000)  # nothing left yet
    asked = ask(w, pk)
    assert asked["otp_required"] is True and asked["challenges"]["incharge"]["masked_target"]
    issued = step(w.sk, pk, "confirm", codes=codes(asked)).json()
    assert issued["state"] == "COMPLETED" and float(issued["lines"][0]["issued"]) == 12
    assert issued["made"]["challan_no"] == issued["issues"][0]["challan_no"] and on_hand(w) == D(2000 - 12)
    assert issued["handing"] == "COLLECTED" and issued["ready"] is None
    back = step(w.sk, pk, "return", line_no=1, qty="2", reason="বেশি ছিল")
    assert back.status_code == 201 and float(back.json()["lines"][0]["returned"]) == 0
    w.approve(back.json()["returns"][0]["id"], w.incharge)
    assert float(send(w.sk, "get", f"{R}{pk}/").json()["lines"][0]["returned"]) == 2
    assert on_hand(w) == D(2000 - 10) and BrReturn.objects.get().qty == D(2)


# ---------------------------------------------------------------- draft and approval
def test_what_the_incharge_writes_for_a_person_goes_to_the_aen(org, w, django_capture_on_commit_callbacks):
    """CO-203: it was approved at once (D-BR-088). Their own step is skipped, but somebody is always asked."""
    from apps.br_org.models import Employee
    from apps.br_store import approval_notices

    approval_notices.connect()  # another test may have cleared the bus
    Employee.objects.filter(pk=w.man.pk).update(user=w.req)
    doc = make(w, w.ic, via="OFFICE", requester=str(w.man.pk), qty="7")
    with django_capture_on_commit_callbacks(execute=True):
        done = step(w.ic, doc["id"], "submit")
    assert done.status_code == 200, done.json()
    assert done.json()["state"] == "PENDING_APPROVAL"
    assert send(w.ic, "get", "/approvals/inbox/").json()["results"] == []
    assert Delivery.objects.filter(event_code="br.approval.next_step", recipient=w.aen).exists()
    aen = client_for(w.aen, org)
    row = next(x for x in send(aen, "get", "/approvals/inbox/").json()["results"] if x["document_id"] == doc["id"])
    answer = {"action": "APPROVE", "comment": ""}
    with django_capture_on_commit_callbacks(execute=True):
        assert send(aen, "post", f"/approvals/{row['id']}/act/", answer).status_code == 200
    assert Delivery.objects.filter(event_code="br.req.approved").exists()
    issued = hand_out(w, doc["id"])
    assert issued["state"] == "COMPLETED" and on_hand(w) == D(2000 - 7)


def test_the_office_can_write_it_for_a_person_and_the_draft_can_change(org, w):
    doc = make(w, w.sk, via="OFFICE", requester=str(w.man.pk))
    assert doc["via"] == "OFFICE" and doc["requester_en"] == "Rahim"
    changed = send(
        w.sk, "patch", f"{R}{doc['id']}/", {"lines": [{"item": str(w.store.item.pk), "qty": "5"}], "purpose": "x"}
    )
    assert changed.status_code == 200 and float(changed.json()["lines"][0]["asked"]) == 5
    assert step(w.sk, doc["id"], "cancel").json()["state"] == "CANCELLED"


def test_only_a_keeper_with_the_permission_may_raise_one_for_another_person(org, w):
    refused = send(
        w.rc, "post", R, body(w, via="OFFICE", requester=str(w.man.pk))
    )  # a requester has no `br.req.raise_for`
    assert refused.status_code == 403  # D-BR-048 (10)


def test_the_requester_is_told_when_the_office_raises_one_for_them(org, w):
    from apps.br_org.models import Employee

    Employee.objects.filter(pk=w.man.pk).update(user=w.req)  # the person the keeper writes it for has a login
    doc = make(w, w.sk, via="OFFICE", requester=str(w.man.pk))
    assert Delivery.objects.filter(event_code="br.req.raised_for", recipient=w.req).exists(), doc["id"]
    # Chrome walk 6: "ready to collect" went to the keeper who typed it, not to the person who asked
    step(w.sk, doc["id"], "submit")
    step(w.ic, doc["id"], "approve")
    assert step(w.sk, doc["id"], "ready").status_code == 200
    told = Delivery.objects.filter(event_code="br.req.ready").values_list("recipient_id", flat=True)
    assert set(told) == {w.req.pk}


def test_wrong_input_is_named(org, w):
    assert send(w.rc, "post", R, {**body(w), "lines": []}).status_code == 400
    bad = send(w.rc, "post", R, body(w, qty="0"))
    assert bad.status_code == 400 and bad.json()["error"]["details"][0]["field"] == "lines[1].qty"
    assert send(w.rc, "post", R, {**body(w), "via": "FAX"}).status_code == 400
    assert send(w.rc, "post", R, {**body(w), "office": "NOPE"}).status_code == 404


def test_approving_more_than_asked_is_refused_and_zero_everywhere_too(org, w):
    pk = sent(w, "20")
    assert step(w.ic, pk, "approve", quantities={"1": "25"}).status_code == 400
    assert step(w.ic, pk, "approve", quantities={"1": "0"}).status_code == 400
    assert step(w.ic, pk, "approve", quantities={"9": "1"}).status_code == 400


def test_approve_without_quantities_approves_what_was_asked(org, w):
    pk = sent(w, "20")
    assert float(step(w.ic, pk, "approve").json()["lines"][0]["approved"]) == 20


def test_send_back_and_reject_need_a_reason_and_tell_the_requester(org, w):
    a, b = sent(w), sent(w)
    assert step(w.ic, a, "send-back").status_code == 400
    assert step(w.ic, a, "send-back", comment="fix").json()["state"] == "DRAFT"
    assert step(w.ic, b, "reject", comment="no").json()["state"] == "REJECTED"
    codes = set(Delivery.objects.values_list("event_code", flat=True))
    assert {"br.req.created", "br.req.sent_back", "br.req.rejected"} <= codes


def test_forward_up_hands_the_approval_to_the_sub_division(org, w):
    pk = sent(w)
    targets = send(w.ic, "get", f"{R}{pk}/forward-targets/").json()
    assert str(w.aen.pk) in [t["id"] for t in targets]
    forwarded = step(w.ic, pk, "forward", to=str(w.aen.pk), comment="above my limit")
    assert forwarded.status_code == 200
    assert step(w.ic, pk, "approve").status_code in (403, 404)  # no longer theirs
    assert step(client_for(w.aen, org), pk, "approve", quantities={"1": "20"}).json()["state"] == "APPROVED"


def test_the_sub_division_can_forward_a_second_time_to_the_division(org, w):
    """4.5 / D-BR-074: In-Charge to AEN, then AEN to DEN; the DEN cannot send it further down or sideways."""
    pk = sent(w)
    step(w.ic, pk, "forward", to=str(w.aen.pk))
    aen = client_for(w.aen, org)
    targets = send(aen, "get", f"{R}{pk}/forward-targets/").json()
    assert str(w.den.pk) in [t["id"] for t in targets] and str(w.aen.pk) not in [t["id"] for t in targets]
    assert step(aen, pk, "forward", to=str(w.den.pk), comment="over my limit").status_code == 200
    assert step(aen, pk, "approve").status_code in (403, 404)  # no longer the AEN's
    assert step(client_for(w.den, org), pk, "approve", quantities={"1": "20"}).json()["state"] == "APPROVED"


def test_forward_is_refused_while_handing_over_is_off(org, w):
    settings_services.set_value(w.admin, "workflow.allow_delegation", False, organization=org)
    settings_selectors.bump_version()
    pk = sent(w)
    assert step(w.ic, pk, "forward").status_code == 400


# ---------------------------------------------------------------- partial issue
def test_a_partial_issue_leaves_the_rest_open_with_its_own_challan_numbers(org, w):
    pk = approved(w, ask="20")
    first = hand_out(w, pk, **{"1": "8"})
    assert first["state"] == "PARTIALLY_ISSUED" and float(first["lines"][0]["issued"]) == 8
    second = hand_out(w, pk)
    assert second["state"] == "COMPLETED" and float(second["lines"][0]["issued"]) == 20
    assert len({i["challan_no"] for i in second["issues"]}) == 2 and BrReqIssue.objects.count() == 2
    told = Delivery.objects.filter(event_code="br.req.issued", channel="IN_APP").order_by("created_at")
    issues = BrReqIssue.objects.order_by("created_at")
    # the receiver learns the challan number and the items, in both languages (docs/WORKFLOW.md, "Stock out")
    for message, issue, qty in zip(told, issues, ("8", "12"), strict=True):
        asked = issue.requisition.number
        bn, en = (message.body, message.body_alt) if "চালান" in message.body else (message.body_alt, message.body)
        assert issue.challan_no in en and asked in en and f" {qty} " in en
        for number in (issue.challan_no, asked, f" {qty}টি"):  # numbers follow the language
            assert bangla_digits(number) in bn


def test_putting_more_ready_than_is_held_or_unknown_lines_is_refused(org, w):
    pk = approved(w, ask="5")
    for wrong in ({"1": "9"}, {"4": "1"}, {"1": "abc"}, {"1": "0"}):
        assert step(w.sk, pk, "ready", quantities=wrong).status_code == 400, wrong
    assert BrReqInfo.objects.get(requisition=pk).ready_at is None and on_hand(w) == D(2000)


# ---------------------------------------------------------------- the stock held for it
def test_a_count_that_finds_nothing_ends_the_hold_and_names_the_requisition(org, w):
    """CO-216: the items of an approved requisition are not there. The count says so; the requisition stays open."""
    from apps.br_store.tests.test_audit import posted_count

    pk = approved(w)
    done = posted_count(w, "0")
    number = send(w.sk, "get", f"{R}{pk}/").json()["number"]
    assert on_hand(w) == 0 and [(x["type"], x["number"]) for x in done["released"]] == [
        ("workflow.requisition", number)
    ]
    assert send(w.sk, "get", f"{R}{pk}/").json()["state"] == "APPROVED"


def test_ready_takes_what_came_in_since_the_approval(org, w):
    """BUG-222: a count left 5 of the 12 approved; new stock came. The keeper got 5 ready until a job had run."""
    from apps.br_store.tests.test_audit import posted_count

    pk = approved(w)
    posted_count(w, "5")
    w.store.receive(100, "IMP")
    res = step(w.sk, pk, "ready")
    assert res.status_code == 200, res.json()
    assert D(BrReqInfo.objects.get(requisition=pk).ready_qty["1"]) == D(12)


# ---------------------------------------------------------------- scope and lists
def test_another_store_sees_nothing_of_it(org, w):
    pk = approved(w)
    other = client_for(holder(org, "SK-LKM"), org)
    for method, url, data in (
        ("get", f"{R}{pk}/", None),
        ("post", f"{R}{pk}/confirm/", None),
        ("post", f"{R}{pk}/return/", {"line_no": 1, "qty": "1"}),
        ("post", f"{R}{pk}/ready/", None),
        ("post", f"{R}{pk}/otp/", None),
    ):
        assert send(other, method, url, data).status_code == 404
    assert step(client_for(holder(org, "SSAE-LKM"), org), pk, "deny").status_code == 404
    assert send(other, "get", R).json()["results"] == []


def test_a_requester_sees_only_their_own_and_cannot_issue(org, w):
    pk = approved(w)
    mine_other = client_for(holder(org, "SK-CML", "REQ-CML"), org)
    assert send(w.rc, "get", R).json()["count"] == 1
    for name in ("ready", "otp", "confirm", "deny"):
        assert step(w.rc, pk, name).status_code == 403, name
    assert error_code(step(w.rc, pk, "approve")) == "permission_denied"
    assert send(mine_other, "get", f"{R}{pk}/").status_code == 200  # the store's keeper


def test_the_list_has_tabs_with_counts(org, w):
    sent(w)
    approved(w)
    res = send(w.sk, "get", R).json()
    assert res["counts"]["pending"] == 1 and res["counts"]["to_issue"] == 1
    assert [r["state"] for r in send(w.sk, "get", R + "?tab=to_issue").json()["results"]] == ["APPROVED"]
    assert RequisitionState.APPROVED


def test_shortage_is_flagged_on_the_line(org, w):
    pk = sent(w, "5000")
    line = send(w.ic, "get", f"{R}{pk}/").json()["lines"][0]
    assert line["short"] is True and float(line["free"]) == 2000


def test_what_is_short_stays_the_same_when_the_store_holds_what_it_has(org, w):
    """Audit 10.2: approving 2000 of 5000 reserves them, and the line then said 5000 short instead of 3000."""
    pk = sent(w, "5000")
    line = send(w.ic, "get", f"{R}{pk}/").json()["lines"][0]
    assert float(line["short_qty"]) == 3000
    assert step(w.ic, pk, "approve", quantities={"1": "2000"}).status_code == 200
    line = send(w.ic, "get", f"{R}{pk}/").json()["lines"][0]
    assert line["short"] is True and float(line["short_qty"]) == 3000


def test_two_lines_of_one_item_share_what_the_store_holds(org, w):
    item = str(w.store.item.pk)
    pk = make(w, lines=[{"item": item, "qty": "1500"}, {"item": item, "qty": "1500"}])["id"]
    assert step(w.rc, pk, "submit").status_code == 200
    lines = send(w.ic, "get", f"{R}{pk}/").json()["lines"]
    assert [float(x["short_qty"]) for x in lines] == [0, 1000]  # 2000 in the store


def test_nothing_is_short_when_the_store_has_enough_and_a_requester_is_not_told(org, w):
    pk = approved(w, "20", "12")
    line = send(w.ic, "get", f"{R}{pk}/").json()["lines"][0]
    assert line["short"] is False and float(line["short_qty"]) == 0
    assert send(w.rc, "get", f"{R}{pk}/").json()["lines"][0]["short_qty"] is None


def test_the_detail_shows_the_entitlement_and_the_ready_event_is_delivered(org, w):
    from apps.br_comms.models import Delivery

    pk = sent(w, "20")
    step(w.ic, pk, "approve", quantities={"1": "12"})
    assert "entitlement" in send(w.ic, "get", f"{R}{pk}/").json()["lines"][0]
    step(w.sk, pk, "ready")
    assert Delivery.objects.filter(event_code="br.req.ready").exists()
    assert Delivery.objects.filter(event_code="br.req.approved").exists()


def test_a_text_quantity_on_approval_is_a_400_not_a_500(org, w):
    pk = sent(w, "20")
    assert step(w.ic, pk, "approve", quantities={"1": "abc"}).status_code == 400


def test_an_issue_against_a_requisition_prints_a_challan_and_the_code_verifies_it(org, w):
    from apps.br_reports import challan
    from apps.br_reports.models import PaperPrint
    from apps.br_reports.services_papers import public_facts

    pk = sent(w, "20")
    step(w.ic, pk, "approve", quantities={"1": "12"})
    hand_out(w, pk)
    made = BrReqIssue.objects.get()
    res = send(w.sk, "get", f"/docs/issue/{made.pk}/challan.pdf")
    assert res.status_code == 200 and res.content.startswith(b"%PDF")
    data = challan.challan_for_req_issue(made)
    signed = dict(data["signers"])["সরবরাহকারী"]  # whose code let it go
    assert made.confirmed_by is not None and signed["name"]
    assert data["number"] == made.challan_no and len(data["lines"]) == 1 and "একশত" not in data["lines"][0]["words"]
    key = PaperPrint.objects.get(paper_id=made.pk).key  # what the QR opens
    assert public_facts(key)["number"] == made.challan_no
    outsider = client_for(holder(org, "SK-LKM"), org)
    assert send(outsider, "get", f"/docs/issue/{made.pk}/challan.pdf").status_code == 404


def test_a_collector_without_a_number_is_refused_only_where_the_code_goes_to_them(org, w):
    from apps.br_org.models import Employee

    Employee.objects.filter(pk=w.man.pk).update(email=None, mobile=None)
    assert send(w.rc, "post", R, body(w)).status_code == 201  # the code goes to the SSAE, not to them
    w.set("br.otp.direct_out_recipient", "both")
    res = send(w.rc, "post", R, body(w))
    assert res.status_code == 400 and "collector_no_contact" in str(res.json())


def test_answering_from_the_approvals_inbox_leaves_the_audit_row_and_tells_the_requester(org, w):
    from core.audit.models import AuditLog

    pk = sent(w)
    inbox = send(w.ic, "get", "/approvals/inbox/").json()["results"]
    row = next(x for x in inbox if x["document_id"] == pk)
    res = send(w.ic, "post", f"/approvals/{row['id']}/act/", {"action": "APPROVE", "comment": "ok"})
    assert res.status_code == 200
    assert AuditLog.objects.filter(action="br_store.req.approved", object_id=pk).exists()
    assert Delivery.objects.filter(event_code="br.req.approved", recipient=w.req).exists()


def test_approving_in_core_s_own_inbox_also_tells_the_requester_once(org, w, django_capture_on_commit_callbacks):
    """4.5: an approval that does not go through BR's endpoint still sends `br.req.approved`, and BR's own does not
    send it twice."""
    pk = sent(w)
    inbox = w.ic.get("/api/v1/approvals/inbox/").json()["results"]
    row = next(x for x in inbox if x["document_id"] == pk)
    with django_capture_on_commit_callbacks(execute=True):
        res = w.ic.post(
            f"/api/v1/approvals/{row['id']}/act/", {"action": "APPROVE", "comment": "ok"}, format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
        )  # fmt: skip
    assert res.status_code == 200, res.content
    rows = Delivery.objects.filter(event_code="br.req.approved", recipient=w.req)
    channels = list(rows.values_list("channel", flat=True))
    assert channels and len(channels) == len(set(channels))  # one delivery per channel: told once, not twice
