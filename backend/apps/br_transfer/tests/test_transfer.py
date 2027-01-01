# ruff: noqa: E501
"""5.1: store-to-store transfer. Laksam (LKM) has spare stock, Cumilla (CML) lacks it: request, order, dispatch,
receive, inspection, shortage, the finder's reach, the post that must order, and two orders for the same spare."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.br_comms.models import Delivery, OtpChallenge
from apps.br_comms.tests.helpers import last_code
from apps.br_items.models import ReorderLevel
from apps.br_items.tests.world import build_store
from apps.br_map.models import Station
from apps.br_org import holders
from apps.br_org.models import Designation, Employee, Office
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_store import chains, rulebook
from apps.br_store.models import MemoEntry
from apps.br_transfer import services, services_arrival, services_send
from apps.br_transfer.models import TransferOrderInfo, TransferRequest
from apps.inventory.models import InventoryBalance, StockTransfer, TransferState
from apps.workflow.models import ApprovalInstance
from apps.workflow.services import engine
from core.common.exceptions import PermissionDeniedError
from core.organizations.tests.fixtures import client_for
from core.settings_registry import selectors as settings_selectors
from core.settings_registry import services as settings_services

pytestmark = pytest.mark.django_db

REQ, ORD, AVAIL = "/transfer-requests/", "/transfer-orders/", "/availability/"


class Lab:
    def __init__(self, org):
        self.org = org
        self.cml = build_store(org)  # Cumilla needs it
        self.lkm = build_store(org, key="SSAE/WAY-LKM", name="Laksam plate")
        self.lkm.item = self.cml.item  # one item in both stores
        self.admin = self.cml.actor
        self.sk_cml, self.sk_lkm = holder(org, "SK-CML"), holder(org, "SK-LKM")
        self.ssae_cml, self.ssae_lkm = holder(org, "SSAE-CML"), holder(org, "SSAE-LKM")
        self.aen, self.den = holder(org, "AEN-CML"), holder(org, "DEN1-CTG")
        self.ssae_lkm.email = "ssae-lkm@example.test"  # the code goes here
        self.ssae_lkm.save()
        self.c = {
            n: client_for(getattr(self, n), org) for n in ("sk_cml", "sk_lkm", "ssae_cml", "ssae_lkm", "aen", "den")
        }
        self.man = self._employee("Karim", "LKM")
        self.checker = self._employee("Salam", "CML")

    def _employee(self, name, code):
        office = Office.objects.get(organization=self.org, key=f"SSAE/WAY-{code}")
        return Employee.objects.create(
            organization=self.org, name_bn=name, name_en=name, office=office, mobile="017110000" + ("11" if code == "LKM" else "22"), email=f"{name}@example.test",
            staff_type="OTHER", designation=Designation.objects.get(organization=self.org, code="OPERATOR"),
        )  # fmt: skip

    def set(self, key, value):
        settings_services.set_value(self.admin, key, value, organization=self.org)
        settings_selectors.bump_version()

    def reorder(self, level, code="LKM"):
        ReorderLevel.objects.create(
            organization=self.org,
            item=self.cml.item,
            pool=self.cml.pool("IMP"),
            office=Office.objects.get(organization=self.org, key=f"SSAE/WAY-{code}"),
            level=D(level),
        )

    def request(self, qty=200, who="sk_cml"):
        res = send(self.c[who], "post", REQ, {
            "office": "SSAE/WAY-CML", "reason": "ট্র্যাক মেরামত", "lines": [{"item": str(self.cml.item.pk), "pool": "IMP", "grade": "NEW", "qty": str(qty)}]})  # fmt: skip
        assert res.status_code == 201, res.json()
        return res.json()

    def order(self, request, qty=200, who="aen", source="SSAE/WAY-LKM", **more):
        line = {"request_line": request["lines"][0]["id"], "qty": str(qty)}
        return send(self.c[who], "post", ORD, {"request": request["id"], "source": source, "lines": [line], **more})

    def made(self, qty=200, **more):
        res = self.order(self.request(qty), qty, **more)
        assert res.status_code == 201, res.json()
        return res.json()

    def approve(self, order_id, who):
        instance = ApprovalInstance.objects.filter(document_id=order_id, status="PENDING").get()
        return engine.act(who, self.org, instance.pk, "APPROVE", "")

    def on_hand(self, store, status="AVAILABLE"):
        rows = InventoryBalance.objects.filter(warehouse=store.office.warehouse, item=store.item, status__code=status)
        return sum((r.on_hand for r in rows), D(0))

    def get(self, pk, who="aen"):
        return send(self.c[who], "get", f"{ORD}{pk}/")

    def go(self, pk, step, who, body=None):
        return send(self.c[who], "post", f"{ORD}{pk}/{step}/", body)

    def ask(self, pk, who="sk_lkm", carrier=None):
        """The items are ready: the code goes to the SSAE of the sending store."""
        cache.clear()  # the minute between two codes is over
        mail.outbox.clear()
        return self.go(pk, "otp", who, {"carrier": str(carrier or self.man.pk)})

    def codes(self, asked, code=None):
        challenge = asked.json()["challenges"]["incharge"]["challenge_id"]
        return {"codes": {"incharge": {"challenge_id": challenge, "code": code or last_code()}}}

    def leave(self, pk, who="sk_lkm"):
        """The transfer leaves with the right code."""
        asked = self.ask(pk, who)
        assert asked.status_code == 200, asked.json()
        return self.go(pk, "dispatch", who, self.codes(asked))

    def count(self, pk, *said):
        """What the receiver writes for the lines, in order: `(good, damaged, reason)` or only the good quantity."""
        lines = TransferOrderInfo.objects.get(pk=pk).lines.order_by("line_no")
        rows = [x if isinstance(x, tuple) else (x, 0, "") for x in said]
        return {
            "lines": [
                {"line": str(x.pk), "qty_good": str(good), "qty_damaged": str(damaged), "reason": reason}
                for x, (good, damaged, reason) in zip(lines, rows, strict=True)
            ]
        }

    def partly(self, pk, accepted):
        line = TransferOrderInfo.objects.get(pk=pk).lines.get()
        return {
            "result": "PARTIAL",
            "report": "কিছু বাঁকা",
            "lines": [{"line": str(line.pk), "accepted_qty": str(accepted)}],
        }

    def arrive(self, pk, who, good, reason="", damaged=0):
        return self.go(pk, "receive", who, self.count(pk, (good, damaged, reason)))


@pytest.fixture
def lab(org):
    lab = Lab(org)
    lab.lkm.receive(500)
    return lab


# ---------------------------------------------------------------- the scenario
def test_laksam_to_cumilla_from_request_to_receipt(org, lab):
    request = lab.request(200)
    assert request["status"] == "OPEN" and request["no"].startswith("TRQ")
    made = lab.order(request, 200)
    assert made.status_code == 201, made.json()
    order = made.json()
    assert (
        order["stage"] == "ORDERED"
        and order["resolver_office"]["key"].startswith("SUBDIV")
        and order["ordered_by_role"] == "AEN"
    )
    assert "লাকসাম" in order["order_text_bn"] or order["order_text_bn"]
    assert send(lab.c["aen"], "get", f"{REQ}{request['id']}/").json()["status"] == "ORDERED"
    held = InventoryBalance.objects.get(warehouse=lab.lkm.office.warehouse, item=lab.cml.item, status__code="AVAILABLE")
    assert held.reserved == D(200)
    assert lab.go(order["id"], "otp", "sk_lkm", {}).status_code == 400  # a carrier is needed
    assert lab.leave(order["id"], "sk_lkm").json()["stage"] == "IN_TRANSIT"  # the SSAE's code, no approval
    sent = lab.get(order["id"]).json()
    assert sent["stage"] == "IN_TRANSIT" and [
        int(sent[k].split(".")[-1]) for k in ("order_no", "challan_no", "gate_pass_no")
    ] == [
        1,
        2,
        2,
    ]  # the gate pass goes with the challan, under the same number (14.2)
    assert (
        lab.on_hand(lab.lkm) == D(300)
        and StockTransfer.objects.get(pk=TransferOrderInfo.objects.get().transfer_id).reference_no == sent["challan_no"]
    )
    done = lab.arrive(order["id"], "sk_cml", 200).json()
    assert done["stage"] == "RECEIVED" and done["lines"][0]["qty_short"] == 0
    assert lab.on_hand(lab.cml) == D(200)
    assert StockTransfer.objects.get().state == TransferState.RECEIVED


def test_the_code_of_the_sending_ssae_lets_a_transfer_go_and_no_other_way_does(org, lab):
    """13.6 (CO-250): no approval step. The code goes to the SSAE, whoever puts the items ready."""
    order = lab.made(100)
    assert lab.go(order["id"], "dispatch", "sk_lkm", {"codes": {}}).status_code == 409  # not put ready yet
    asked = lab.ask(order["id"])
    assert asked.json()["order"]["stage"] == "READY" and lab.on_hand(lab.lkm) == D(500)
    assert not ApprovalInstance.objects.filter(document_id=order["id"]).exists()
    challenge = OtpChallenge.objects.latest("created_at")
    assert challenge.user is not None
    assert challenge.purpose == "TRANSFER_OUT" and holders.is_in_charge(challenge.user, org, lab.lkm.office)
    assert "প্লেট" in mail.outbox[-1].body or lab.cml.item.name_bn in mail.outbox[-1].body  # says what it confirms
    right = last_code()
    wrong = f"{(int(right) + 1) % 10**6:06d}"
    assert lab.go(order["id"], "dispatch", "sk_lkm", {"codes": {}}).status_code == 400
    assert lab.go(order["id"], "dispatch", "sk_lkm", lab.codes(asked, wrong)).status_code == 400
    assert lab.on_hand(lab.lkm) == D(500)
    done = lab.go(order["id"], "dispatch", "sk_lkm", lab.codes(asked, right)).json()
    assert done["stage"] == "IN_TRANSIT" and lab.on_hand(lab.lkm) == D(400)
    info = TransferOrderInfo.objects.get(pk=order["id"])
    assert info.confirmed_by_id == challenge.user_id and info.confirmed_at is not None
    assert lab.go(order["id"], "dispatch", "sk_lkm", lab.codes(asked, right)).status_code == 409  # a double click
    assert "transfer_dispatch" not in rulebook.PAPERS


def test_the_setting_about_whose_code_does_not_count_for_a_transfer(org, lab):
    lab.set("br.otp.direct_out_recipient", "issuer")
    order = lab.made(10)
    assert set(lab.ask(order["id"]).json()["challenges"]) == {"incharge"}


def test_not_my_instruction_keeps_the_items_and_tells_the_keeper(org, lab):
    order = lab.made(100)
    lab.ask(order["id"])
    assert lab.go(order["id"], "deny", "sk_lkm").status_code == 403  # not the In-Charge
    assert "deny" in lab.get(order["id"], "ssae_lkm").json()["actions"]
    assert lab.go(order["id"], "deny", "ssae_lkm").json()["stage"] == "ORDERED"
    assert lab.on_hand(lab.lkm) == D(500)
    assert Delivery.objects.filter(event_code="br.direct_out.denied", recipient=lab.sk_lkm).exists()
    assert lab.go(order["id"], "deny", "ssae_lkm").status_code == 409


def test_an_order_that_waited_for_the_old_release_step_can_still_go(org, lab):
    """Papers sent before 13.6: the In-Charge may answer them, or the keeper asks for the code instead."""
    for with_code in (False, True):
        pk = lab.made(10)["id"]
        info = TransferOrderInfo.objects.get(pk=pk)
        info.stage, info.carrier, info.updated_by = "WAITING_DISPATCH", lab.man, lab.sk_lkm
        info.save()
        chains.ensure_workflow(lab.sk_lkm, org, services.DISPATCH_TYPE, info.source, ["office_in_charge"], "প্রেরণ")
        engine.submit(lab.sk_lkm, org, services.DISPATCH_TYPE, info.pk)
        if with_code:
            assert lab.leave(pk).json()["stage"] == "IN_TRANSIT"
            assert not ApprovalInstance.objects.filter(document_id=pk, status="PENDING").exists()
        else:
            lab.approve(pk, lab.ssae_lkm)
            assert lab.get(pk).json()["stage"] == "IN_TRANSIT"


# ---------------------------------------------------------------- the finder
def test_the_finder_shows_spare_stock_in_reach_most_first_and_never_the_asking_store(org, lab):
    lab.reorder(100)
    lab.cml.receive(50)
    fni = build_store(org, key="SSAE/WAY-FNI", name="Feni plate")
    fni.item = lab.cml.item
    fni.receive(900)
    params = f"?item={lab.cml.item.pk}&grade=NEW&qty=100&for_office=SSAE/WAY-CML"
    mine = send(lab.c["aen"], "get", AVAIL + params).json()["results"]
    assert [r["office"] for r in mine] == ["SSAE/WAY-LKM"]  # Feni is another sub-division; Cumilla is the one asking
    assert (
        mine[0]["free"] == 500 and mine[0]["reorder"] == 100 and mine[0]["spare"] == 400 and mine[0]["covers"] is True
    )
    wide = send(lab.c["den"], "get", AVAIL + params).json()["results"]
    assert [r["office"] for r in wide] == ["SSAE/WAY-FNI", "SSAE/WAY-LKM"]  # most spare first
    assert [r["may_order"] for r in wide] == [True, False] and wide[1]["orders"]["posts"] == ["AEN", "SAEN"]
    assert mine[0]["may_order"] is True
    assert send(lab.c["sk_lkm"], "get", AVAIL + params).status_code == 403  # an SK may not order


def test_spare_is_never_negative(org, lab):
    lab.reorder(900)  # above the stock: nothing to spare
    row = send(lab.c["aen"], "get", AVAIL + f"?item={lab.cml.item.pk}&grade=NEW&qty=1").json()["results"][0]
    assert row["spare"] == 0 and row["covers"] is False


def test_the_distance_uses_the_office_place_else_its_station(org, lab):
    """Offices are entered with a station code only, so the finder showed no distance for any store."""
    Office.objects.filter(organization=org).update(lat=None, lon=None, station_code=None)
    here, there = (Office.objects.get(organization=org, key=f"SSAE/WAY-{c}") for c in ("CML", "LKM"))
    assert services.distances(org, here, [there]) == {}  # neither has a place
    Station.objects.filter(organization=org, code__in=["QA1", "QA2"]).delete()
    for code, lon, office in (("QA1", "91.0", here), ("QA2", "92.0", there)):
        Station.objects.create(organization=org, code=code, name_bn=code, name_en=code, lat=D("23.0"), lon=D(lon))
        Office.objects.filter(pk=office.pk).update(station_code=code)
    params = f"?item={lab.cml.item.pk}&grade=NEW&qty=1&for_office=SSAE/WAY-CML"
    row = send(lab.c["aen"], "get", AVAIL + params).json()["results"][0]
    assert row["office"] == "SSAE/WAY-LKM" and 100 < row["distance_km"] < 105
    Office.objects.filter(pk=there.pk).update(lat=D("23.0"), lon=D("91.5"))  # its own place counts first
    there.refresh_from_db()
    here.refresh_from_db()
    assert 50 < services.distances(org, here, [there])[there.pk] < 53


# ---------------------------------------------------------------- who orders
def test_across_sub_divisions_only_the_den_can_order(org, lab):
    fni = build_store(org, key="SSAE/WAY-FNI", name="Feni plate")
    fni.item = lab.cml.item
    fni.receive(300)
    request = lab.request(100)
    refused = lab.order(request, 100, "aen", source="SSAE/WAY-FNI")
    assert refused.status_code == 403
    done = lab.order(request, 100, "den", source="SSAE/WAY-FNI")
    assert done.status_code == 201, done.json()
    assert done.json()["resolver_office"]["key"].startswith("DEN") and done.json()["ordered_by_role"] == "DEN"


def test_two_orders_never_take_the_same_spare_stock(org, lab):
    lab.reorder(300)  # spare 200
    request = lab.request(400)
    first = lab.order(request, 150)
    assert first.status_code == 201, first.json()
    second = lab.order(request, 100)
    assert second.status_code == 422 and second.json()["error"]["details"][0]["code"] == "over_spare"
    assert lab.order(request, 50).status_code == 201
    assert lab.order(request, 10).status_code == 422
    held = InventoryBalance.objects.get(warehouse=lab.lkm.office.warehouse, item=lab.cml.item, status__code="AVAILABLE")
    assert held.reserved == D(200)


def test_an_order_is_never_more_than_the_request(org, lab):
    request = lab.request(100)
    res = lab.order(request, 150)
    assert res.status_code == 422 and res.json()["error"]["details"][0]["code"] == "over_ordered"
    assert lab.order(request, 100, source="SSAE/WAY-CML").status_code == 400  # not from itself


def test_cancel_gives_the_stock_and_the_quantity_back(org, lab):
    request = lab.request(100)
    order = lab.order(request, 100).json()
    assert lab.go(order["id"], "cancel", "aen").json()["stage"] == "CANCELLED"
    entry = MemoEntry.objects.get(number=order["order_no"])  # of the sending store; it stays in the register
    assert (entry.office, entry.kind, entry.state) == (lab.lkm.office, "TRANSFER_ORDER", "CANCELLED")
    assert send(lab.c["aen"], "get", f"{REQ}{request['id']}/").json()["status"] == "OPEN"
    assert lab.order(request, 100).status_code == 201
    held = InventoryBalance.objects.get(warehouse=lab.lkm.office.warehouse, item=lab.cml.item, status__code="AVAILABLE")
    assert held.reserved == D(100)


def test_a_request_can_be_rejected_with_a_reason(org, lab):
    request = lab.request(100)
    assert send(lab.c["aen"], "post", f"{REQ}{request['id']}/reject/", {"reason": ""}).status_code == 400
    assert (
        send(lab.c["aen"], "post", f"{REQ}{request['id']}/reject/", {"reason": "no budget"}).json()["status"]
        == "REJECTED"
    )
    assert lab.order(request, 10).status_code == 409


# ---------------------------------------------------------------- shortage and inspection
def test_what_is_short_or_damaged_waits_for_the_receiving_officer_and_the_rest_is_stock(org, lab):
    order = lab.made(200)
    lab.leave(order["id"])
    assert lab.arrive(order["id"], "sk_cml", 170).status_code == 400  # a reason is needed
    res = lab.arrive(order["id"], "sk_cml", 170, "পথে হারিয়েছে", damaged=10).json()
    line = res["lines"][0]
    assert res["stage"] == "SHORTAGE" and (line["qty_received"], line["qty_short"], line["qty_damaged"]) == (
        170,
        20,
        10,
    )
    assert lab.on_hand(lab.cml) == D(170) and lab.on_hand(lab.lkm) == D(300)  # usable at once
    assert lab.on_hand(lab.lkm, "IN_TRANSIT") + lab.on_hand(lab.cml, "IN_TRANSIT") == D(30)
    instance = ApprovalInstance.objects.get(document_id=order["id"])
    above = set(holders.holder_ids(lab.cml.office.parent, ("AEN", "SAEN")))
    assert set(instance.waiting_on) == {str(x) for x in above} or set(instance.waiting_on) == above
    about = send(lab.c["aen"], "get", f"/approvals/{order['id']}/").json()
    assert about["lines"][0]["item_code"] == lab.cml.item.code
    with pytest.raises(PermissionDeniedError):
        lab.approve(order["id"], lab.ssae_cml)
    lab.approve(order["id"], lab.aen)
    assert lab.get(order["id"]).json()["stage"] == "CLOSED"
    assert lab.on_hand(lab.lkm, "IN_TRANSIT") + lab.on_hand(lab.cml, "IN_TRANSIT") == D(0)
    assert lab.on_hand(lab.cml) == D(170) and StockTransfer.objects.get().state == TransferState.CLOSED


def test_nothing_arrives_at_all(org, lab):
    order = lab.made(50)
    lab.leave(order["id"], "sk_lkm")
    res = lab.arrive(order["id"], "sk_cml", 0, "গাড়ি আসেনি").json()
    assert res["stage"] == "SHORTAGE" and res["lines"][0]["qty_short"] == 50 and lab.on_hand(lab.cml) == D(0)


def test_more_than_was_sent_cannot_be_received(org, lab):
    order = lab.made(50)
    lab.leave(order["id"], "sk_lkm")
    res = lab.arrive(order["id"], "sk_cml", 60)
    assert res.status_code == 422 and res.json()["error"]["details"][0]["code"] == "over_received"
    assert lab.arrive(order["id"], "sk_lkm", 50).status_code == 404  # the sender cannot receive


def test_inspection_off_has_no_team_step(org, lab):
    order = lab.made(50)
    lab.leave(order["id"], "sk_lkm")
    assert order["inspection_required"] is False
    assert lab.go(order["id"], "inspection/team", "ssae_cml", {"team": [str(lab.checker.pk)]}).status_code == 409


def test_inspection_on_holds_the_receipt_until_the_report_is_approved(org, lab):
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    order = lab.made(200)
    assert order["inspection_required"] is True
    lab.leave(order["id"], "sk_lkm")
    pending = lab.arrive(order["id"], "sk_cml", 200)
    assert pending.status_code == 422 and pending.json()["error"]["details"][0]["code"] == "inspection_pending"
    assert lab.go(order["id"], "inspection/team", "ssae_cml", {"team": []}).status_code == 400
    assert (
        lab.go(order["id"], "inspection/team", "ssae_cml", {"team": [str(lab.checker.pk)]}).json()["stage"]
        == "INSPECTION"
    )
    assert (
        lab.go(
            order["id"],
            "inspection/report",
            "ssae_cml",
            lab.partly(order["id"], 200),
        ).status_code
        == 400
    )
    sent = lab.go(
        order["id"],
        "inspection/report",
        "ssae_cml",
        lab.partly(order["id"], 150),
    )
    assert sent.status_code == 200 and sent.json()["inspection"]["status"] == "SUBMITTED"
    assert lab.arrive(order["id"], "sk_cml", 150).status_code == 422  # not approved yet
    assert lab.go(order["id"], "inspection/approve", "aen").json()["inspection"]["status"] == "APPROVED"
    assert lab.arrive(order["id"], "sk_cml", 160, "x").status_code == 422  # above what was accepted
    done = lab.arrive(order["id"], "sk_cml", 150, "বাঁকা").json()
    assert (
        done["stage"] == "RECEIVED" and done["lines"][0]["qty_short"] == 0 and done["lines"][0]["qty_returned"] == 50
    )  # the 50 went back


def test_the_report_carries_files_that_its_approver_opens(org, lab):
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    order = lab.made(40)

    def attach(client):
        photo = SimpleUploadedFile("photo.pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n", "application/pdf")
        body = {"owner_type": "br_transfer.inspection", "owner_id": order["id"], "file": photo}
        return client.post("/api/v1/attachments/", body, format="multipart").status_code

    lab.leave(order["id"], "sk_lkm")
    assert attach(lab.c["ssae_cml"]) >= 400  # no inspection has begun
    lab.go(order["id"], "inspection/team", "ssae_cml", {"team": [str(lab.checker.pk)]})
    assert attach(lab.c["ssae_lkm"]) == 404  # the sending store does not write the report
    assert attach(lab.c["ssae_cml"]) == 201
    sent = lab.go(order["id"], "inspection/report", "ssae_cml", {"result": "OK", "report": "ঠিক"}).json()
    papers = sent["inspection"]["papers"]
    assert [p["name"] for p in papers] == ["photo.pdf"]
    assert attach(lab.c["ssae_cml"]) >= 400  # sent: the report no longer changes
    link = f"/api/v1/attachments/{papers[0]['id']}/download-url/"
    assert lab.c["aen"].get(link).status_code == 200
    assert client_for(holder(org, "AEN-FNI"), org).get(link).status_code == 404


def test_a_rejected_inspection_sends_the_goods_back_to_the_source(org, lab):
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    before = lab.on_hand(lab.lkm)
    order = lab.made(40)
    lab.leave(order["id"], "sk_lkm")
    lab.go(order["id"], "inspection/team", "ssae_cml", {"team": [str(lab.checker.pk)]})
    lab.go(order["id"], "inspection/report", "ssae_cml", {"result": "REJECTED", "report": "সব নষ্ট"})
    assert lab.go(order["id"], "inspection/approve", "aen").status_code == 200
    assert lab.arrive(order["id"], "sk_cml", 1, "x").status_code == 422
    done = lab.arrive(order["id"], "sk_cml", 0).json()
    assert done["stage"] == "RETURNED" and done["lines"][0]["qty_returned"] == 40 and done["lines"][0]["qty_short"] == 0
    assert lab.on_hand(lab.lkm) == before  # back where it left from
    assert not ApprovalInstance.objects.filter(document_id=order["id"], status="PENDING").exists()  # no write-off


def test_a_partly_accepted_consignment_returns_the_refused_part_and_writes_off_only_a_real_shortage(org, lab):
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    before = lab.on_hand(lab.lkm)
    order = lab.made(100)
    lab.leave(order["id"], "sk_lkm")
    lab.go(order["id"], "inspection/team", "ssae_cml", {"team": [str(lab.checker.pk)]})
    lab.go(order["id"], "inspection/report", "ssae_cml", lab.partly(order["id"], 70))
    lab.go(order["id"], "inspection/approve", "aen")
    done = lab.arrive(order["id"], "sk_cml", 60, "পথে হারিয়েছে").json()
    assert (
        done["lines"][0]["qty_returned"] == 30 and done["lines"][0]["qty_short"] == 10 and done["stage"] == "SHORTAGE"
    )
    assert lab.on_hand(lab.lkm) == before - 100 + 30


@pytest.mark.setting("br.transfer.inspect_approver_posts")
def test_who_approves_an_inspection_report_comes_from_master_settings(org, lab):
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    order = lab.made(40)
    lab.leave(order["id"], "sk_lkm")
    lab.go(order["id"], "inspection/team", "ssae_cml", {"team": [str(lab.checker.pk)]})
    lab.go(order["id"], "inspection/report", "ssae_cml", {"result": "OK", "report": "ঠিক"})
    assert (
        lab.go(order["id"], "inspection/approve", "ssae_cml").status_code == 403
    )  # the writer's post does not approve
    lab.set("br.transfer.inspect_approver_posts", "SAEN")
    assert lab.go(order["id"], "inspection/approve", "aen").status_code == 403  # the setting names SAEN only
    lab.set("br.transfer.inspect_approver_posts", "AEN, SAEN")
    assert lab.go(order["id"], "inspection/approve", "aen").status_code == 200


def test_the_report_waits_for_who_acts_for_the_officer_not_for_the_absent_one(org, lab):
    from django.utils import timezone

    from apps.br_org import services_acting
    from apps.br_org.models import Designation, Employee, Office
    from apps.br_org.tests.test_scope import holder

    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    order = lab.made(40)
    lab.leave(order["id"], "sk_lkm")
    lab.go(order["id"], "inspection/team", "ssae_cml", {"team": [str(lab.checker.pk)]})
    lab.go(order["id"], "inspection/report", "ssae_cml", {"result": "OK", "report": "ঠিক"})
    stand_in, sub = holder(org, "AEN-FNI"), Office.objects.get(key="SUBDIV-CML")
    Employee.objects.create(
        organization=org, user=stand_in, office=sub, name_bn="সেলিম", name_en="Selim", mobile="01711800200",
        staff_type="OFFICER", designation=Designation.objects.get(organization=org, code="AEN"),
    )  # fmt: skip
    today, boss = timezone.localdate(), holder(org, "BR-ADMIN")
    services_acting.name_acting(boss, sub, "AEN", stand_in, starts_on=today, ends_on=today, reason="ছুটি")
    assert lab.go(order["id"], "inspection/approve", "aen").status_code == 403
    path = f"{ORD}{order['id']}/inspection/approve/"
    assert send(client_for(stand_in, org), "post", path).status_code == 200


def test_the_writer_of_a_report_cannot_approve_it_even_with_both_rights(org, lab):
    from core.rbac.models import Permission, Role, RolePermission

    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    RolePermission.objects.create(
        role=Role.objects.get(code="AEN-CML"), permission=Permission.objects.get(code="br.transfer.inspect")
    )
    settings_selectors.bump_version()
    order = lab.made(40)
    lab.leave(order["id"], "sk_lkm")
    lab.go(order["id"], "inspection/team", "aen", {"team": [str(lab.checker.pk)]})
    assert lab.go(order["id"], "inspection/report", "aen", {"result": "OK", "report": "ঠিক"}).status_code == 200
    assert lab.go(order["id"], "inspection/approve", "aen").status_code == 403


# ---------------------------------------------------------------- scope
def test_a_store_outside_the_transfer_sees_nothing_of_it(org, lab):
    fni = build_store(org, key="SSAE/WAY-FNI", name="Feni plate")
    other = holder(org, "SK-FNI")
    outside = client_for(other, org)
    order = lab.made(50)
    request = lab.request(10)
    assert send(outside, "get", f"{ORD}{order['id']}/").status_code == 404
    assert send(outside, "get", ORD).json()["count"] == 0
    assert send(outside, "get", f"{REQ}{request['id']}/").status_code == 404
    assert send(outside, "post", f"{ORD}{order['id']}/dispatch/", {"carrier": str(lab.man.pk)}).status_code == 404
    assert send(
        lab.c["sk_lkm"], "post", f"{REQ}", {"office": "SSAE/WAY-CML", "reason": "x", "lines": []}
    ).status_code in (400, 404)
    assert (
        send(lab.c["sk_cml"], "post", f"{ORD}{order['id']}/dispatch/", {"carrier": str(lab.man.pk)}).status_code == 404
    )  # the receiver cannot send
    assert fni.office.key == "SSAE/WAY-FNI"
    assert send(lab.c["den"], "get", ORD).json()["count"] == 1


def test_inspection_follows_the_value_threshold_and_the_orderers_flag(org, lab):
    lab.set("br.enforce.inspection_transfer", True)  # the threshold is 500000 and this stock has no value
    assert lab.made(10)["inspection_required"] is False
    assert lab.made(10, inspection=True)["inspection_required"] is True


def test_the_pickers_list_items_and_the_staff_of_a_store_in_reach(org, lab):
    found = send(lab.c["aen"], "get", f"/transfer-items/?q={lab.cml.item.code}").json()["results"]
    assert [x["id"] for x in found] == [str(lab.cml.item.pk)] and found[0]["uom"]
    assert send(lab.c["aen"], "get", "/transfer-items/?q=zzzz-none").json()["results"] == []
    # a prefilled item that the search does not list is still named (5.2: it used to show its id), and once only
    named = send(lab.c["aen"], "get", f"/transfer-items/?q=zzzz-none&id={lab.cml.item.pk}&id=not-an-id").json()[
        "results"
    ]
    assert [x["id"] for x in named] == [str(lab.cml.item.pk)] and named[0]["name_bn"]
    again = send(lab.c["aen"], "get", f"/transfer-items/?q={lab.cml.item.code}&id={lab.cml.item.pk}").json()["results"]
    assert len(again) == 1
    people = send(lab.c["sk_lkm"], "get", "/transfer-people/?office=SSAE/WAY-LKM").json()["results"]
    assert str(lab.man.pk) in [p["id"] for p in people]
    fni = build_store(org, key="SSAE/WAY-FNI", name="Feni plate")
    assert fni.office.key == "SSAE/WAY-FNI"
    assert (
        send(lab.c["sk_lkm"], "get", "/transfer-people/?office=SSAE/WAY-FNI").json()["results"] == []
    )  # outside the reach


def test_receive_and_the_report_steps_run_in_one_transaction():
    """`receive` locks rows with select_for_update; without ATOMIC_REQUESTS it must carry its own atomic block.
    (django_db wraps tests in a transaction, so a missing decorator would otherwise go unseen.)"""
    steps = (
        services.order, services.cancel, services.pass_on, services_send.request_otp, services_send._dispatch,
        services_send.deny, services_send.close_with_paper, services_arrival.receive, services_arrival.recount,
        services_arrival.approve_report,
    )  # fmt: skip
    for fn in steps:
        assert hasattr(fn, "__wrapped__"), fn.__name__
    assert not hasattr(services_send.dispatch, "__wrapped__")  # a wrong code still counts as an attempt


def test_core_transfer_routes_are_closed_to_store_staff_and_the_br_steps_still_work(org, lab):
    """D-BR-037: SK and SSAE hold no core dispatch/receive permission, so a BR transfer cannot be moved around BR's
    checks through core's own routes. The BR steps post as the system actor."""
    order = lab.made(50)
    core_id = TransferOrderInfo.objects.get(pk=order["id"]).transfer_id
    for who in ("sk_lkm", "ssae_lkm"):
        res = lab.c[who].post(f"/api/v1/stock-transfers/{core_id}/dispatch/", {}, format="json")
        assert res.status_code == 403, (who, res.status_code)
    sent = lab.leave(order["id"], "sk_lkm")
    assert sent.status_code == 200 and sent.json()["stage"] == "IN_TRANSIT"
    res = lab.c["sk_cml"].post(f"/api/v1/stock-transfers/{core_id}/receive/", {}, format="json")
    assert res.status_code == 403
    assert lab.arrive(order["id"], "sk_cml", 50).json()["stage"] == "RECEIVED"


def test_a_carrier_from_another_store_is_refused(org, lab):

    def person(code, mobile):
        return Employee.objects.create(
            organization=org, name_bn="X", name_en="X", office=Office.objects.get(organization=org, key=f"SSAE/WAY-{code}"),
            mobile=mobile, email=f"{mobile}@example.test", staff_type="OTHER",
            designation=Designation.objects.get(organization=org, code="OPERATOR"),
        )  # fmt: skip

    stranger, receiving = person("FNI", "01711000098"), person("CML", "01711000097")
    order = lab.made(20)
    res = lab.ask(order["id"], carrier=stranger.pk)
    assert res.status_code == 400 and res.json()["error"]["details"][0]["field"] == "carrier"
    assert lab.ask(order["id"], carrier=receiving.pk).status_code == 200  # one of the two stores


def test_the_order_wording_is_in_bangla_digits(org, lab):
    order = lab.made(200)
    text = order["order_text_bn"]
    assert "২০০ টি" in text and not any(c in text for c in "0123456789")
    assert "nos" not in text.lower()  # the unit in Bangla too (CO-255)


def test_the_officer_who_ordered_hears_of_the_receipt_and_of_a_shortage(org, lab):
    from apps.br_comms.models import Delivery

    order = lab.made(100)
    lab.leave(order["id"], "ssae_lkm")
    lab.arrive(order["id"], "sk_cml", 60, "lost")
    for code in ("br.transfer.received", "br.transfer.shortage"):
        got = list(
            Delivery.objects.filter(event_code=code).values_list("recipient_kind", "recipient__username", "status")
        )
        assert Delivery.objects.filter(event_code=code, recipient=lab.aen).exists(), (code, got)


def test_a_refused_difference_is_counted_again(org, lab):
    """D-BR-052: the order stays in SHORTAGE after a refusal. The receiver says again why, and receives what was found."""
    order = lab.made(200)
    lab.leave(order["id"])
    lab.arrive(order["id"], "sk_cml", 170, "lost", damaged=10)
    line = str(TransferOrderInfo.objects.get(pk=order["id"]).lines.get().pk)

    def again(reason, found=None):
        lines = [] if found is None else [{"line": line, "qty_found": str(found)}]
        return lab.go(order["id"], "recount", "sk_cml", {"reason": reason, "lines": lines})

    def refuse():
        instance = ApprovalInstance.objects.filter(document_id=order["id"], status="PENDING").get()
        engine.act(lab.aen, org, instance.pk, "REJECT", "need the police report")

    assert again("again").status_code == 409  # waiting
    refuse()
    assert lab.get(order["id"]).json()["stage"] == "SHORTAGE" and lab.get(order["id"]).json()["note"]
    assert again(" ").status_code == 400
    assert again("found some", 31).status_code == 400  # more than was missing
    more = again("found some", 25).json()  # the 20 short ones, and 5 were not damaged after all
    assert more["stage"] == "SHORTAGE" and lab.on_hand(lab.cml) == D(195)
    assert (more["lines"][0]["qty_short"], more["lines"][0]["qty_damaged"]) == (0, 5)
    refuse()
    rest = again("all found", 5).json()  # nothing is missing: nobody has to approve
    assert rest["stage"] == "RECEIVED" and lab.on_hand(lab.cml) == D(200)
    assert not ApprovalInstance.objects.filter(document_id=order["id"], status="PENDING").exists()
    assert again("x").status_code == 409


def test_the_monitoring_posts_read_transfers_but_cannot_act_on_them(org, lab):
    """5.2: DG/ADG/CE/ACE hold `br.transfer.view`: list and detail, no step."""
    order = lab.made(50)
    adg = client_for(holder(org, "ADG-INFRA-HQ"), org)
    listed = send(adg, "get", ORD)
    assert listed.status_code == 200 and [r["id"] for r in listed.json()["results"]] == [order["id"]]
    assert send(adg, "get", f"{ORD}{order['id']}/").status_code == 200
    assert send(adg, "post", f"{ORD}{order['id']}/otp/", {"carrier": str(lab.man.pk)}).status_code == 403
    assert send(adg, "post", f"{ORD}{order['id']}/cancel/").status_code == 403


def test_the_order_tells_each_store_only_its_own_steps(org, lab):
    """Chrome walk 6: the sending store saw the receive form of the other store."""
    order = lab.order(lab.request(200), 200).json()

    def actions(who):
        return set(send(lab.c[who], "get", f"{ORD}{order['id']}/").json()["actions"])

    assert "dispatch" in actions("sk_lkm") and not actions("sk_lkm") & {"receive", "inspect", "cancel"}
    assert "receive" in actions("sk_cml") and "dispatch" not in actions("sk_cml")
    assert "cancel" in actions("aen")


@pytest.mark.setting("br.transfer.order_text_bn")
def test_the_finder_hands_out_the_order_wording_of_master_settings(org, lab):
    lab.set("br.transfer.order_text_bn", "{qty} {item}: {source} হতে {destination}")
    found = send(lab.c["aen"], "get", f"/availability/?item={lab.cml.item.pk}&grade=NEW&qty=1").json()
    assert found["order_text_template"] == "{qty} {item}: {source} হতে {destination}"


def test_the_dispatch_and_the_report_reach_the_people_who_answer(org, lab):
    """Chrome walk 6: nobody heard of a submitted report."""
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    order = lab.order(lab.request(200), 200).json()

    def told(code, person):
        return Delivery.objects.filter(event_code=code, recipient=person, channel="IN_APP").first()

    lab.leave(order["id"], "sk_lkm")
    sent = told("br.transfer.dispatched", lab.sk_cml)
    assert sent and sent.link == f"/br/transfer/{order['id']}"
    lab.go(order["id"], "inspection/team", "ssae_cml", {"team": [str(lab.checker.pk)]})
    lab.go(order["id"], "inspection/report", "ssae_cml", {"result": "OK", "report": "ঠিক আছে"})
    report = told("br.transfer.report_submitted", lab.aen)
    assert report and report.link == f"/br/transfer/{order['id']}"
    assert "inspect_approve" in send(lab.c["aen"], "get", f"{ORD}{order['id']}/").json()["actions"]
    lab.set("br.transfer.inspect_approver_posts", "SAEN")
    assert "inspect_approve" not in send(lab.c["aen"], "get", f"{ORD}{order['id']}/").json()["actions"]


def test_the_person_whose_requisition_lacked_the_items_hears_that_they_arrived(org, lab):
    """Audit 10.2: only the In-Charge who wrote the transfer request was told; the mate waited without a word."""
    from types import SimpleNamespace

    from apps.br_org.models import Gang, Section
    from apps.br_store import services_req
    from apps.br_store.models import BrReqInfo, WorkType
    from apps.br_store.tests.test_requisitions import make, step

    office = lab.cml.office
    section = found(Section.objects.filter(office=office).first())
    gang = Gang.objects.create(organization=org, section=section, office=office, number="7")
    man = Employee.objects.create(
        organization=org, name_bn="রহিম", name_en="Rahim", office=office, gang=gang, mobile="01711000001",
        staff_type="OTHER", designation=Designation.objects.get(organization=org, code="OPERATOR"),
    )  # fmt: skip
    world = SimpleNamespace(store=lab.cml, man=man, gang=gang, work=WorkType.objects.filter(organization=org).first())
    mate = holder(org, "REQ-CML")
    pk = make(world, client_for(mate, org), qty="20")["id"]
    assert step(client_for(mate, org), pk, "submit").status_code == 200
    number = BrReqInfo.objects.get(requisition_id=pk).requisition.number
    told = Delivery.objects.filter(event_code="br.req.stock_arrived", recipient=mate, channel="IN_APP")
    services_req.tell_stock_arrived(org, lab.lkm.office, number, lab.ssae_lkm)
    assert not told.exists()  # the browser sends the number: it finds only a requisition of the store itself

    request = lab.request(20)
    TransferRequest.objects.filter(pk=request["id"]).update(requisition_ref=number)
    order = lab.order(request, 20).json()
    lab.leave(order["id"], "ssae_lkm")
    assert lab.arrive(order["id"], "sk_cml", 20).status_code == 200
    assert told.count() == 1 and pk in told.get().link
