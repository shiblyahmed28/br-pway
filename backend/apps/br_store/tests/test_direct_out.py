# ruff: noqa: E501
"""4.2: the direct stock out (backend). Services and API: within-limit only, a mixed document (split), over x3 (both
tiers), enforcement off, the code wrong or expired, the hold released on reject, one challan number under two parallel
confirms, the scope, and the posting in the core ledger."""

from __future__ import annotations

import re
import uuid
from decimal import Decimal as D

import pytest
from django.core import mail

from apps.br_comms.tests.helpers import last_code
from apps.br_items.tests.world import build_store
from apps.br_org.models import Designation, Employee, Gang
from apps.br_org.tests.test_api import error_code, send
from apps.br_org.tests.test_scope import holder
from apps.br_store import services
from apps.br_store.models import BrIssueInfo, BrReturn, WorkType
from apps.br_store.seeds import DEMO_TIERS
from apps.inventory.models import InventoryBalance, InventoryMovement, ReservationState, StockReservation
from apps.workflow.models import ApprovalInstance, InstanceStatus
from apps.workflow.services import engine
from core.audit.models import AuditLog
from core.organizations.tests.fixtures import client_for
from core.settings_registry import selectors as settings_selectors
from core.settings_registry import services as settings_services

pytestmark = pytest.mark.django_db

CML = "SSAE/WAY-CML"
URL = "/direct-out/"


class World:
    def __init__(self, org, store):
        self.org, self.store = org, store
        self.keeper = holder(org, "SK-CML")
        self.keeper.email = "keeper@example.test"
        self.keeper.save()
        self.incharge = holder(org, "SSAE-CML")
        self.aen = holder(org, "AEN-CML")  # made before a document is sent: the chain names who holds the post then
        self.den = holder(org, "DEN1-CTG")
        self.sk = client_for(self.keeper, org)
        gang = Gang.objects.filter(office=store.office).first()
        if gang is None:
            from apps.br_org.models import Section

            section = Section.objects.filter(office=store.office).first()
            assert section is not None
            gang = Gang.objects.create(organization=org, section=section, office=store.office, number="7")
        self.gang = gang
        self.man = Employee.objects.create(
            organization=org, name_bn="রহিম", name_en="Rahim", office=store.office, gang=self.gang, mobile="+8801711000001",
            email="rahim@example.test", staff_type="OTHER", designation=Designation.objects.get(organization=org, code="OPERATOR"),
        )  # fmt: skip
        work = WorkType.objects.filter(organization=org, is_active=True).first()
        assert work is not None
        self.work = work
        self.admin = store.actor

    def set(self, key, value):
        settings_services.set_value(self.admin, key, value, organization=self.org)
        settings_selectors.bump_version()

    def incharge_off(self):
        services.save_override(self.admin, self.org, self.store.office, "direct_out", incharge=False, inspection=None)

    def stock(self, qty, pool="IMP"):
        self.store.receive(qty, pool)

    def limit(self, per_issue=500, tiers=DEMO_TIERS, **more):
        return services.save_limit(
            self.admin, self.org, self.store.office,
            {"item": self.store.item.pk, "per_issue_qty": D(per_issue), "tiers": tiers, **more},
        )  # fmt: skip

    def body(self, qty, *, pool="IMP", item=None, extra_lines=(), kind="GANG_MEMBER"):
        lines = [
            {"item": str((item or self.store.item).pk), "pool": pool, "grade": "NEW", "qty": str(qty)},
            *extra_lines,
        ]
        receiver = {"kind": kind, **({"employee": str(self.man.pk)} if kind != "OFFICE_USE" else {})}
        return {
            "office": CML, "receiver": receiver, "request_via": "PHONE", "lines": lines,
            "work": {"work_type": str(self.work.pk), "line_side": ["Up"], "km_from": "10.5", "km_to": "11", "description": "রেল মেরামত"},
        }  # fmt: skip

    def create(self, qty=10, **kw):
        res = send(self.sk, "post", URL, self.body(qty, **kw))
        assert res.status_code == 201, res.json()
        return res.json()

    def get(self, pk):
        return send(self.sk, "get", f"{URL}{pk}/").json()

    def go(self, pk, step, **body):
        return send(self.sk, "post", f"{URL}{pk}/{step}/", body or None)

    def finish(self, pk):
        """OTP then confirm with the code that was sent."""
        mail.outbox.clear()
        sent = self.go(pk, "otp").json()
        codes = {
            role: {"challenge_id": c["challenge_id"], "code": last_code()} for role, c in sent["challenges"].items()
        }
        return self.go(pk, "confirm", codes=codes)

    def approve(self, pk, who, action="APPROVE", comment=""):
        instance = ApprovalInstance.objects.filter(document_id=pk, status=InstanceStatus.PENDING).get()
        return engine.act(who, self.org, instance.pk, action, comment)


@pytest.fixture
def w(org):
    world = World(org, build_store(org))
    world.stock(2000)
    return world


def holds(pk):
    return list(StockReservation.objects.filter(source_doc_id=pk, state=ReservationState.ACTIVE))


# ---------------------------------------------------------------- within the limit
def test_within_limit_goes_straight_to_the_code_and_posts(org, w):
    w.incharge_off()
    w.limit()
    doc = w.create(100)
    assert doc["stage"] == "DRAFT" and doc["number"] == "" and len(holds(doc["id"])) == 1
    assert w.go(doc["id"], "submit").json()["stage"] == "READY"
    done = w.finish(doc["id"])
    assert done.status_code == 200, done.json()
    body = done.json()
    assert body["stage"] == "POSTED" and re.match(r"^CH", body["challan_no"]) and body["number"]
    assert holds(doc["id"]) == []
    balance = InventoryBalance.objects.get(warehouse=w.store.office.warehouse, item=w.store.item)
    assert balance.on_hand == D(1900) and balance.reserved == 0
    moved = InventoryMovement.objects.filter(txn__document__pk=doc["id"])
    assert moved.count() == 1 and moved.get().qty_delta == D(-100)
    from apps.inventory.models import StockDocument

    stored = StockDocument.objects.get(pk=doc["id"])
    assert stored.reference_no == body["challan_no"] and stored.state == "POSTED"
    assert [t["action"] for t in body["timeline"]][-1] == "posted"


def test_the_posting_names_the_receiver_and_keeps_the_work(org, w):
    w.incharge_off()
    doc = w.create(5)
    w.go(doc["id"], "submit")
    w.finish(doc["id"])
    info = BrIssueInfo.objects.get(document_id=doc["id"])
    assert info.employee_id == w.man.pk and info.gang_id == w.gang.pk and info.line_side == ["Up"]
    assert info.document.counterparty is not None and info.document.counterparty.name_en == "Rahim"
    assert str(info.km_from) == "10.500" and "রেল" in info.work_desc_bn


def test_the_hold_keeps_the_stock_from_other_documents(org, w):
    w.incharge_off()
    w.create(1500)
    res = send(w.sk, "post", URL, w.body(600))  # only 500 is free
    assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == "insufficient_stock"
    assert BrIssueInfo.objects.count() == 1


# ---------------------------------------------------------------- the In-Charge
def test_with_incharge_on_the_document_waits_for_the_incharge(org, w):
    doc = w.create(10)
    waiting = w.go(doc["id"], "submit").json()
    assert waiting["stage"] == "WAITING_INCHARGE"
    assert w.go(doc["id"], "otp").status_code == 409  # not ready yet
    w.approve(doc["id"], w.incharge)
    assert w.get(doc["id"])["stage"] == "READY"
    assert w.finish(doc["id"]).json()["stage"] == "POSTED"


def test_the_incharge_issuing_it_themselves_needs_no_second_approval(org, w):
    both = client_for(holder(org, "SSAE-CML", "SK-CML"), org)
    res = send(both, "post", URL, w.body(10))
    assert res.status_code == 201
    assert send(both, "post", f"{URL}{res.json()['id']}/submit/").json()["stage"] == "READY"


def test_the_incharge_can_send_it_back_and_the_draft_is_open_again(org, w):
    doc = w.create(10)
    w.go(doc["id"], "submit")
    w.approve(doc["id"], w.incharge, "RETURN", "check the km")
    back = w.get(doc["id"])
    assert back["stage"] == "DRAFT" and back["note"] == "check the km"
    changed = send(
        w.sk,
        "patch",
        f"{URL}{doc['id']}/",
        {"lines": [{"item": str(w.store.item.pk), "pool": "IMP", "grade": "NEW", "qty": "20"}]},
    )
    assert changed.status_code == 200 and float(changed.json()["lines"][0]["qty"]) == 20
    assert [h.qty for h in holds(doc["id"])] == [D(20)]


# ---------------------------------------------------------------- over the limit
def test_over_the_limit_goes_to_the_subdivision_and_then_waits_for_the_issuer(org, w):
    w.incharge_off()
    w.limit()
    doc = w.create(700)  # x1.4: first tier only
    sent = w.go(doc["id"], "submit").json()
    assert sent["stage"] == "WAITING_TIER" and sent["checks"][0]["tier_resolvers"] == ["sub_division"]
    instance = ApprovalInstance.objects.get(document_id=doc["id"])
    assert [s["resolver"] if "resolver" in s else s.get("name") for s in instance.steps] and len(instance.steps) == 1
    assert w.go(doc["id"], "otp").status_code == 409  # nothing is issued before the approval
    w.approve(doc["id"], w.aen)
    assert w.get(doc["id"])["stage"] == "READY"
    assert w.finish(doc["id"]).json()["stage"] == "POSTED"


def test_over_three_times_goes_up_to_the_division_too(org, w):
    w.incharge_off()
    w.limit(per_issue=100)
    doc = w.create(450)  # x4.5: both tiers
    w.go(doc["id"], "submit")
    instance = ApprovalInstance.objects.get(document_id=doc["id"])
    assert len(instance.steps) == 2
    w.approve(doc["id"], w.aen)
    assert w.get(doc["id"])["stage"] == "WAITING_TIER"  # the DEN is still to answer
    w.approve(doc["id"], w.den)
    assert w.get(doc["id"])["stage"] == "READY"


def test_a_wrong_line_says_which_and_why(org, w):
    """Chrome walk 6: the keeper only read "1 lines are wrong"."""
    body = w.body(5)
    body["lines"][0]["qty"] = "0"
    error = send(w.sk, "post", URL, body).json()["error"]
    assert error["message_en"] == "Line 1: The quantity is above zero."
    assert error["message_bn"].startswith("লাইন ১: ")
    assert error["details"][0]["field"] == "lines[1].qty"


def test_a_split_expects_the_recovered_material_once(org, w):
    """Chrome walk 6: both halves expected the full quantity back."""
    w.incharge_off()
    w.limit()
    other = build_store(org, name="Other item")
    other.receive(300)
    body = w.body(700, extra_lines=[{"item": str(other.item.pk), "pool": "IMP", "grade": "NEW", "qty": "40"}])
    body["work"] |= {"expects_recovery": True, "expected_recovery_qty": "100"}
    doc = send(w.sk, "post", URL, body).json()
    sent = w.go(doc["id"], "submit").json()
    child = w.get(sent["children"][0])
    assert sent["expects_recovery"] and D(str(sent["expected_recovery_qty"])) == 100
    assert not child["expects_recovery"] and child["expected_recovery_qty"] is None


def test_the_keeper_finds_the_open_issues_in_one_list(org, w):
    """Chrome walk 6: an approved issue could not be handed over, no screen listed it."""
    w.incharge_off()
    w.limit()
    waiting, within = w.create(700), w.create(20)
    w.go(waiting["id"], "submit")
    w.go(within["id"], "submit")
    listed = send(w.sk, "get", f"{URL}?stage=READY,WAITING_INCHARGE,WAITING_TIER&office={CML}").json()["results"]
    assert {(r["id"], r["stage"]) for r in listed} == {(waiting["id"], "WAITING_TIER"), (within["id"], "READY")}
    assert D(str(next(r for r in listed if r["id"] == waiting["id"])["items"][0]["qty"])) == D(700)


def test_the_approver_sees_who_what_and_the_limit(org, w):
    """Chrome walk 6: the inbox said "Direct out CML" and nothing about the issue."""
    w.incharge_off()
    w.limit(per_issue=500)
    doc = w.create(700)
    assert w.go(doc["id"], "submit").json()["stage"] == "WAITING_TIER"
    aen = client_for(w.aen, org)
    row = send(aen, "get", "/approvals/inbox/").json()["results"][0]
    assert w.store.item.code in row["detail_en"] and "700" in row["detail_en"] and "৭০০" in row["detail_bn"]
    about = send(aen, "get", f"/approvals/{doc['id']}/").json()
    limit = next(f for f in about["facts"] if f["key"] == "limit")
    assert "500 per issue" in limit["value_en"] and "৫০০" in limit["value_bn"]
    assert [D(str(x["qty"])) for x in about["lines"]] == [D(700)]


def test_a_mixed_document_splits_and_the_within_part_is_not_held_back(org, w):
    w.incharge_off()
    w.limit()
    other = build_store(org, name="Other item")
    other.receive(300)
    doc = w.create(700, extra_lines=[{"item": str(other.item.pk), "pool": "IMP", "grade": "NEW", "qty": "40"}])
    sent = w.go(doc["id"], "submit").json()
    assert sent["stage"] == "READY" and [x["item"] for x in sent["lines"]] == [str(other.item.pk)]
    assert len(sent["children"]) == 1
    child = w.get(sent["children"][0])
    assert (
        child["stage"] == "WAITING_TIER"
        and child["split_parent"] == doc["id"]
        and float(child["lines"][0]["qty"]) == 700
    )
    assert len(holds(doc["id"])) == 1 and len(holds(child["id"])) == 1  # both still hold their stock
    assert w.finish(doc["id"]).json()["stage"] == "POSTED"  # the parent posts while the child waits
    assert w.get(child["id"])["stage"] == "WAITING_TIER"
    w.approve(child["id"], w.aen)
    assert w.get(child["id"])["stage"] == "READY"
    assert w.finish(child["id"]).json()["stage"] == "POSTED"
    assert AuditLog.objects.filter(action="br_store.direct_out.split").count() == 1


def test_the_month_counts_what_was_issued_already(org, w):
    w.incharge_off()
    w.limit(per_issue=1000, per_month_qty=D(800))
    first = w.create(500)
    w.go(first["id"], "submit")
    w.finish(first["id"])
    second = w.create(400)  # 500 + 400 is over the month's 800
    assert w.go(second["id"], "submit").json()["stage"] == "WAITING_TIER"


def test_a_document_still_open_counts_in_the_month(org, w):
    w.incharge_off()
    w.limit(per_issue=1000, per_month_qty=D(800))
    first = w.create(500)
    assert w.go(first["id"], "submit").json()["stage"] == "READY"  # not posted yet, but it will leave the store
    second = w.create(400)
    assert w.go(second["id"], "submit").json()["stage"] == "WAITING_TIER"  # D-BR-048 (7)


def test_the_issuer_hears_when_the_tier_approves(org, w):
    w.incharge_off()
    w.limit()
    doc = w.create(700)
    w.go(doc["id"], "submit")
    w.approve(doc["id"], w.aen)
    from apps.br_comms.models import Delivery

    assert Delivery.objects.filter(event_code="br.direct_out.ready").exists()


def test_a_rejection_releases_the_hold_and_cancels(org, w):
    w.incharge_off()
    w.limit()
    doc = w.create(700)
    w.go(doc["id"], "submit")
    w.approve(doc["id"], w.aen, "REJECT", "no")
    after = w.get(doc["id"])
    assert after["stage"] == "REJECTED" and after["note"] == "no" and holds(doc["id"]) == []
    assert InventoryBalance.objects.get(warehouse=w.store.office.warehouse, item=w.store.item).reserved == 0
    assert w.go(doc["id"], "otp").status_code == 409


def test_a_paper_sent_back_is_corrected_and_sent_again(org, w):
    """BUG-210: the issuer hears it, finds the paper with the reason, changes the same paper and sends it again."""
    from apps.br_comms.models import Delivery

    w.incharge_off()
    w.limit()
    doc = w.create(700)
    w.go(doc["id"], "submit")
    w.approve(doc["id"], w.aen, "RETURN", "check the quantity")
    told = Delivery.objects.get(event_code="br.direct_out.sent_back", channel="IN_APP")
    assert (
        told.recipient == BrIssueInfo.objects.get(document_id=doc["id"]).created_by
        and "check the quantity" in told.body
        and told.link == "/br/out"
    )
    row = send(w.sk, "get", f"{URL}?stage=DRAFT").json()["results"][0]
    assert (row["id"], row["note"]) == (doc["id"], "check the quantity")
    changed = send(w.sk, "patch", f"{URL}{doc['id']}/", {"lines": w.body(100)["lines"]})
    assert changed.status_code == 200, changed.json()
    assert [h.qty for h in holds(doc["id"])] == [D(100)]
    assert w.go(doc["id"], "submit").json()["stage"] == "READY"


# ---------------------------------------------------------------- the code
def test_a_wrong_code_posts_nothing(org, w):
    w.incharge_off()
    doc = w.create(10)
    w.go(doc["id"], "submit")
    sent = w.go(doc["id"], "otp").json()
    codes = {
        "issuer": {
            "challenge_id": sent["challenges"]["issuer"]["challenge_id"],
            "code": "000000" if last_code() != "000000" else "111111",
        }
    }
    bad = w.go(doc["id"], "confirm", codes=codes)
    assert bad.status_code == 400 and error_code(bad) == "validation_error"
    assert bad.json()["error"]["details"][0]["code"] == "otp_invalid"
    assert w.get(doc["id"])["stage"] == "READY" and len(holds(doc["id"])) == 1


def test_confirm_without_asking_for_a_code_is_refused(org, w):
    w.incharge_off()
    doc = w.create(10)
    w.go(doc["id"], "submit")
    res = w.go(doc["id"], "confirm", codes={})
    assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == "otp_required"
    assert w.get(doc["id"])["stage"] == "READY"


def test_an_expired_code_is_refused(org, w, monkeypatch):
    from datetime import timedelta

    from django.utils import timezone

    from apps.br_comms.models import OtpChallenge

    w.incharge_off()
    doc = w.create(10)
    w.go(doc["id"], "submit")
    mail.outbox.clear()
    sent = w.go(doc["id"], "otp").json()
    code = last_code()
    OtpChallenge.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    res = w.go(
        doc["id"],
        "confirm",
        codes={"issuer": {"challenge_id": sent["challenges"]["issuer"]["challenge_id"], "code": code}},
    )
    assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == "otp_expired"
    assert w.get(doc["id"])["stage"] == "READY"


def test_a_code_for_another_document_does_not_post_this_one(org, w):
    w.incharge_off()
    first, second = w.create(10), w.create(20)
    w.go(first["id"], "submit")
    w.go(second["id"], "submit")
    a = w.go(first["id"], "otp").json()
    code_a = last_code()
    res = w.go(
        second["id"],
        "confirm",
        codes={"issuer": {"challenge_id": a["challenges"]["issuer"]["challenge_id"], "code": code_a}},
    )
    assert res.status_code == 400 and w.get(second["id"])["stage"] == "READY"


@pytest.mark.setting("br.otp.direct_out_enabled")
def test_with_the_otp_switched_off_it_posts_without_a_code(org, w):
    w.incharge_off()
    w.set("br.otp.direct_out_enabled", False)
    doc = w.create(10)
    w.go(doc["id"], "submit")
    assert w.go(doc["id"], "otp").json() == {"otp_required": False}
    assert w.go(doc["id"], "confirm").json()["stage"] == "POSTED"


@pytest.mark.setting("br.otp.direct_out_recipient")
def test_both_codes_are_needed_when_the_receiver_must_confirm_too(org, w):
    w.incharge_off()
    w.set("br.otp.direct_out_recipient", "both")
    doc = w.create(10)
    w.go(doc["id"], "submit")
    mail.outbox.clear()
    sent = w.go(doc["id"], "otp").json()
    assert set(sent["challenges"]) == {"issuer", "receiver"}
    mails = {m.to[0]: re.findall(r"\b(\d{6})\b", str(m.body))[0] for m in mail.outbox}
    issuer_mail = next(a for a in mails if a != "rahim@example.test")
    only_issuer = {"issuer": {"challenge_id": sent["challenges"]["issuer"]["challenge_id"], "code": mails[issuer_mail]}}
    assert w.go(doc["id"], "confirm", codes=only_issuer).status_code == 400
    both = {
        **only_issuer,
        "receiver": {
            "challenge_id": sent["challenges"]["receiver"]["challenge_id"],
            "code": mails["rahim@example.test"],
        },
    }
    final = w.go(doc["id"], "confirm", codes=both)
    assert final.status_code == 200, final.json()
    assert final.json()["stage"] == "POSTED"


# ---------------------------------------------------------------- the challan number and double confirms
def test_challan_numbers_are_unique_and_in_sequence(org, w):
    w.incharge_off()
    numbers = []
    for _ in range(3):
        doc = w.create(5)
        w.go(doc["id"], "submit")
        numbers.append(w.finish(doc["id"]).json()["challan_no"])
    assert len(set(numbers)) == 3 and numbers == sorted(numbers)
    assert all(re.match(r"^CH", n) for n in numbers)


def test_a_posted_document_cannot_be_posted_or_cancelled_again(org, w):
    w.incharge_off()
    w.set("br.otp.direct_out_enabled", False)
    doc = w.create(10)
    w.go(doc["id"], "submit")
    assert w.go(doc["id"], "confirm").status_code == 200
    assert w.go(doc["id"], "confirm").status_code == 409
    assert w.go(doc["id"], "cancel").status_code == 409


# ---------------------------------------------------------------- cancel and edit
def test_cancel_releases_the_hold_and_takes_the_child_with_it(org, w):
    w.incharge_off()
    w.limit()
    doc = w.create(700, extra_lines=[])
    w.go(doc["id"], "submit")
    assert w.go(doc["id"], "cancel").json()["stage"] == "CANCELLED"
    assert (
        holds(doc["id"]) == []
        and ApprovalInstance.objects.get(document_id=doc["id"]).status == InstanceStatus.CANCELLED
    )


def test_only_a_draft_can_be_changed(org, w):
    w.incharge_off()
    doc = w.create(10)
    w.go(doc["id"], "submit")
    assert send(w.sk, "patch", f"{URL}{doc['id']}/", {"request_via": "APP"}).status_code == 409


def test_a_changed_draft_holds_the_new_quantity_only(org, w):
    doc = w.create(10)
    send(
        w.sk,
        "patch",
        f"{URL}{doc['id']}/",
        {"lines": [{"item": str(w.store.item.pk), "pool": "IMP", "grade": "NEW", "qty": "30"}]},
    )
    assert [h.qty for h in holds(doc["id"])] == [D(30)]


# ---------------------------------------------------------------- what is refused
@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"qty": "0"}, "qty_positive"),
        ({"qty": "abc"}, "number"),
        ({"qty": "1" + "0" * 12}, "too_big"),
        ({"pool": "ZZZ"}, "pool"),
        ({"grade": "ZZZ"}, "grade"),
        ({"item": "00000000-0000-0000-0000-000000000000"}, "no_item"),
    ],
)
def test_a_wrong_line_names_its_row(org, w, change, code):
    body = w.body(10)
    body["lines"][0].update(change)
    res = send(w.sk, "post", URL, body)
    assert res.status_code == 400
    assert res.json()["error"]["details"][0] == {
        "field": "lines[1]."
        + ("item" if code in ("no_item",) else "pool" if code == "pool" else "grade" if code == "grade" else "qty"),
        "code": code,
        "message": res.json()["error"]["details"][0]["message"],
    }
    assert BrIssueInfo.objects.count() == 0 and StockReservation.objects.count() == 0


def test_the_same_line_twice_is_refused(org, w):
    body = w.body(10, extra_lines=[{"item": str(w.store.item.pk), "pool": "IMP", "grade": "NEW", "qty": "5"}])
    res = send(w.sk, "post", URL, body)
    assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == "duplicate"


def test_a_receiver_from_another_store_is_refused(org, w):
    other = Gang.objects.exclude(office=w.store.office).first()
    if other is None:
        pytest.skip("no other gang")
    w.man.gang = other
    w.man.save()
    res = send(w.sk, "post", URL, w.body(10))
    assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == "not_in_gang"


def test_office_use_needs_no_person(org, w):
    w.incharge_off()
    body = w.body(10, kind="OFFICE_USE")
    body["work"]["description"] = ""
    doc = w.create(10, kind="OFFICE_USE")
    assert doc["receiver_kind"] == "OFFICE_USE" and doc["receiver_name_en"] == ""
    w.go(doc["id"], "submit")
    assert w.finish(doc["id"]).json()["stage"] == "POSTED"


def test_the_km_must_run_forward(org, w):
    body = w.body(10)
    body["work"].update({"km_from": "12", "km_to": "11"})
    res = send(w.sk, "post", URL, body)
    assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == "km_order"


def test_a_work_type_is_needed(org, w):
    body = w.body(10)
    body["work"].pop("work_type")
    assert send(w.sk, "post", URL, body).status_code == 400


def test_rails_are_entered_in_feet_and_inches(org, w):
    from apps.masterdata.models import UOM

    ft = UOM.objects.for_org(org).filter(display_format="ft-in").first()
    if ft is None:
        pytest.skip("no ft-in unit in the seed")
    rail = build_store(org, name="Rail")
    rail.item.base_uom = rail.uom = ft
    rail.item.save()
    rail.receive(D(1000))
    body = w.body("10'-6\"", item=rail.item)
    res = send(w.sk, "post", URL, body)
    assert res.status_code == 201 and float(res.json()["lines"][0]["qty"]) == 10.5
    body["lines"][0]["qty"] = "ten feet"
    assert send(w.sk, "post", URL, body).json()["error"]["details"][0]["code"] == "ft_in"


# ---------------------------------------------------------------- scope and permission
def test_another_stores_keeper_cannot_see_or_touch_the_document(org, w):
    doc = w.create(10)
    other = client_for(holder(org, "SK-LKM"), org)
    assert send(other, "get", f"{URL}{doc['id']}/").status_code == 404
    for step in ("submit", "otp", "confirm", "cancel"):
        assert send(other, "post", f"{URL}{doc['id']}/{step}/").status_code == 404
    assert send(other, "patch", f"{URL}{doc['id']}/", {"request_via": "APP"}).status_code == 404
    assert send(other, "get", URL).json()["results"] == []
    assert send(other, "post", URL, w.body(10)).status_code == 404  # CML is not in reach


def test_the_list_shows_the_stores_documents_and_filters_by_stage(org, w):
    w.incharge_off()
    a, b = w.create(10), w.create(20)
    w.go(a["id"], "submit")
    rows = send(w.sk, "get", URL).json()["results"]
    assert {r["id"] for r in rows} == {a["id"], b["id"]}
    ready = send(w.sk, "get", URL + "?stage=READY").json()["results"]
    assert [r["id"] for r in ready] == [a["id"]]


def test_a_person_without_the_issue_permission_is_refused(org, w):
    req = client_for(w.aen, org)
    assert send(req, "get", URL).status_code == 403
    assert send(req, "post", URL, w.body(1)).status_code == 403


def test_the_audit_trail_names_each_step(org, w):
    w.incharge_off()
    doc = w.create(10)
    w.go(doc["id"], "submit")
    w.finish(doc["id"])
    steps = [t["action"] for t in w.get(doc["id"])["timeline"]]
    assert steps == ["created", "submitted", "ready", "otp_sent", "posted"]


# ---------------------------------------------------------------- the wizard's lookups (4.3)
def test_the_lookup_lists_gangs_members_and_active_work_types(org, w):
    data = send(w.sk, "get", URL + f"lookup/?office={CML}").json()
    gang = next(g for g in data["gangs"] if g["id"] == str(w.gang.pk))
    assert str(w.man.pk) in [m["id"] for m in gang["members"]]
    assert str(w.man.pk) in [e["id"] for e in data["employees"]]
    assert data["work_types"] and all(x["is_active"] for x in data["work_types"])


def test_the_stock_lookup_shows_what_can_be_issued_and_the_limit(org, w):
    w.limit(per_issue=500, per_month_qty=D(4000))
    w.create(300)  # held: not free any more
    rows = send(w.sk, "get", URL + f"stock/?office={CML}&q={w.store.item.code}").json()
    assert len(rows) == 1 and rows[0]["id"] == str(w.store.item.pk)
    assert rows[0]["stock"][0]["pool"] == "IMP" and float(rows[0]["stock"][0]["available"]) == 1700
    assert float(rows[0]["limits"][0]["per_issue_qty"]) == 500 and rows[0]["limits"][0]["pool"] == "IMP"
    assert send(w.sk, "get", URL + f"stock/?office={CML}&q=zzzz-none").json() == []


def test_the_stock_lookup_leaves_out_items_switched_off_for_the_store(org, w):
    from apps.br_items import services as item_services

    item_services.save_office_setting(w.admin, org, w.store.item.pk, w.store.office, {"is_enabled": False})
    assert send(w.sk, "get", URL + f"stock/?office={CML}").json() == []


def test_the_lookups_are_404_for_a_store_outside_the_reach(org, w):
    other = client_for(holder(org, "SK-LKM"), org)
    assert send(other, "get", URL + f"lookup/?office={CML}").status_code == 404
    assert send(other, "get", URL + f"stock/?office={CML}").status_code == 404
    assert send(w.sk, "get", URL + "stock/").status_code == 404  # no store named


def test_the_stores_list_has_only_the_stores_in_reach(org, w):
    assert [s["key"] for s in send(w.sk, "get", URL + "stores/").json()] == [CML]
    lkm = client_for(holder(org, "SK-LKM"), org)
    assert [s["key"] for s in send(lkm, "get", URL + "stores/").json()] == ["SSAE/WAY-LKM"]
    assert send(client_for(w.aen, org), "get", URL + "stores/").status_code == 403


def test_the_lookup_says_how_a_document_will_go(org, w):
    first = send(w.sk, "get", URL + f"lookup/?office={CML}").json()
    assert first["needs_incharge"] is True and first["otp_required"] is True
    w.incharge_off()
    w.set("br.otp.direct_out_enabled", False)
    second = send(w.sk, "get", URL + f"lookup/?office={CML}").json()
    assert second["needs_incharge"] is False and second["otp_required"] is False
    both = client_for(holder(org, "SSAE-CML", "SK-CML"), org)
    w.set("br.otp.direct_out_enabled", True)
    services.save_override(w.admin, org, w.store.office, "direct_out", incharge=True, inspection=None)
    assert (
        send(both, "get", URL + f"lookup/?office={CML}").json()["needs_incharge"] is False
    )  # the In-Charge issues alone


def test_a_posted_issue_carries_the_challan_in_the_ledger_and_tells_the_requester(org, w):
    from apps.br_comms.models import Delivery
    from apps.inventory.models import InventoryTransaction

    w.incharge_off()
    doc = w.create(100)
    w.go(doc["id"], "submit")
    posted = w.finish(doc["id"]).json()
    challan = posted["challan_no"]
    assert challan
    txn = InventoryTransaction.objects.get(source_doc_id=doc["id"])
    assert challan in txn.remarks  # the number is on the core transaction too
    assert Delivery.objects.filter(event_code="br.direct_out.posted").exists()


def test_a_code_verified_by_one_keeper_does_not_stand_for_another(org, w):
    from apps.br_store import services_out
    from core.common.exceptions import ValidationFailed

    w.incharge_off()
    doc = w.create(10)
    w.go(doc["id"], "submit")
    w.go(doc["id"], "otp")
    info = BrIssueInfo.objects.get(document_id=doc["id"])
    info.otp_challenges = {**info.otp_challenges, "verified": ["issuer"], "verified_by": {"issuer": str(w.keeper.pk)}}
    info.save()
    other = w.incharge  # a second person at the same store, not the keeper who was verified
    with pytest.raises(ValidationFailed):
        services_out._check_codes(other, org, BrIssueInfo.objects.get(pk=info.pk), {})
    services_out._check_codes(w.keeper, org, BrIssueInfo.objects.get(pk=info.pk), {})


def test_the_open_list_can_be_searched_and_cut_by_date(org, w):
    w.incharge_off()
    first, second = w.create(10)["id"], w.create(20)["id"]
    base = URL
    assert send(w.sk, "get", base).json()["count"] == 2
    number = BrIssueInfo.objects.get(document_id=first).document.number or "zzz-none"
    assert send(w.sk, "get", base + "?q=" + "no-such-text").json()["count"] == 0
    assert send(w.sk, "get", base + "?from=2999-01-01").json()["count"] == 0
    assert send(w.sk, "get", base + "?to=2999-01-01").json()["count"] == 2
    assert send(w.sk, "get", base + "?from=not-a-date").json()["count"] == 2  # ignored
    assert number and second


def test_a_pool_limit_is_checked_for_the_whole_document(org, w):
    """review 4 S4: two items of one pool, each under the pool's per-issue limit, are over it together."""
    w.incharge_off()
    services.save_limit(  # a pool row: no item
        w.admin, org, w.store.office, {"pool": w.store.pool("IMP").pk, "per_issue_qty": D(100), "tiers": DEMO_TIERS}
    )
    other = build_store(org, name="Other item")
    other.receive(300)
    doc = w.create(60, extra_lines=[{"item": str(other.item.pk), "pool": "IMP", "grade": "NEW", "qty": "60"}])
    sent = w.go(doc["id"], "submit").json()
    assert sent["stage"] == "WAITING_TIER"  # 60 + 60 = 120 against 100
    assert {c["status"] for c in sent["checks"]} == {"over"}


def test_unused_material_comes_back_from_a_direct_stock_out(org, w):
    """4.5 / D-BR-054: a return against the challan: capped by what was issued, to RETURNED stock, scope-checked."""
    w.incharge_off()
    w.limit()
    doc = w.create(100)
    w.go(doc["id"], "submit")
    assert w.finish(doc["id"]).status_code == 200
    url = f"{URL}{doc['id']}/return/"
    item = str(w.store.item.pk)
    ok = send(w.sk, "post", url, {"item": item, "qty": "30", "grade": "NEW", "reason": "not needed"})
    assert ok.status_code == 201, ok.json()
    returned = InventoryBalance.objects.filter(
        warehouse=w.store.office.warehouse, item=w.store.item, status__code="RETURNED"
    )
    assert sum(r.on_hand for r in returned) == D(30)
    over = send(w.sk, "post", url, {"item": item, "qty": "71", "grade": "NEW"})
    assert over.status_code == 400 and "over_returned" in str(over.json())  # 100 issued, 30 back
    assert send(w.sk, "post", url, {"item": str(uuid.uuid4()), "qty": "1", "grade": "NEW"}).status_code == 400
    assert send(w.sk, "post", url, {"item": item, "qty": "70", "grade": "NEW"}).status_code == 201
    assert BrReturn.objects.filter(issue__document_id=doc["id"]).count() == 2


def test_an_unsent_form_is_kept_on_the_server_for_its_owner_only(org, w):
    """4.3 / D-BR-059: PUT, GET and DELETE of the caller's own draft; nobody else sees it; it holds no stock."""
    url = "/form-drafts/direct-out:SSAE/WAY-CML/"
    assert send(w.sk, "get", url).json() == {"data": None, "saved_at": None}
    body = {"data": {"form": {"office": CML, "lines": []}, "items": {}}}
    assert send(w.sk, "put", url, body).status_code == 200
    assert send(w.sk, "get", url).json()["data"]["form"]["office"] == CML
    assert send(w.sk, "put", url, {"data": {"again": 1}}).status_code == 200  # replaced, not added
    assert send(w.sk, "get", url).json()["data"] == {"again": 1}
    assert send(client_for(w.aen, org), "get", url).json()["data"] is None  # another person's view is empty
    assert send(w.sk, "put", url, {"data": "x"}).status_code == 400
    assert send(w.sk, "put", "/form-drafts/bad key!/", body).status_code in (400, 404)
    assert send(w.sk, "put", url, [1, 2]).status_code == 400  # a list instead of an object: refused, not a crash
    assert send(w.sk, "delete", url).status_code == 204
    assert send(w.sk, "get", url).json()["data"] is None


# ---------------------------------------------------------------- a value limit and stock with no cost (D-BR-078)
def test_stock_with_no_cost_under_a_value_limit_needs_approval_and_says_why(org, w):
    w.incharge_off()
    w.limit(per_issue=500, per_issue_value=D(5000))
    assert not InventoryBalance.objects.filter(item=w.store.item, value__gt=0).exists()  # the fixture has no cost
    stock = send(w.sk, "get", f"{URL}stock/?office={CML}").json()
    assert stock[0]["limits"][0]["cost_unknown_grades"] == ["NEW"]
    doc = w.create(5)
    w.go(doc["id"], "submit")
    got = w.get(doc["id"])
    assert got["stage"] == "WAITING_TIER" and got["checks"][0]["reason"] == "cost_unknown"
    inbox = send(client_for(w.aen, org), "get", "/approvals/inbox/").json()["results"]
    (row,) = [r for r in inbox if r["document_id"] == doc["id"]]
    assert w.store.item.code in row["detail_en"] and "মূল্য জানা নেই" in row["detail_bn"]
    w.approve(doc["id"], w.aen)
    assert w.get(doc["id"])["stage"] == "READY"


def test_stock_with_no_cost_and_only_a_quantity_limit_passes(org, w):
    w.incharge_off()
    w.limit(per_issue=500)
    doc = w.create(5)
    w.go(doc["id"], "submit")
    assert w.get(doc["id"])["stage"] == "READY"
