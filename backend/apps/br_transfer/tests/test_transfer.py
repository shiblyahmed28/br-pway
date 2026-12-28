# ruff: noqa: E501
"""5.1: store-to-store transfer. Laksam (LKM) has spare stock, Cumilla (CML) lacks it: request, order, dispatch,
receive, inspection, shortage, the finder's reach, the post that must order, and two orders for the same spare."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.br_comms.models import Delivery
from apps.br_items.models import ReorderLevel
from apps.br_items.tests.world import build_store
from apps.br_map.models import Station
from apps.br_org.models import Designation, Employee, Office
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_store import services as store_services
from apps.br_transfer import services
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

    def incharge_off(self, *offices):
        for key in offices or ("LKM",):
            store_services.save_override(
                self.admin,
                self.org,
                Office.objects.get(organization=self.org, key=f"SSAE/WAY-{key}"),
                "transfer_dispatch",
                incharge=False,
                inspection=None,
            )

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
        return send(
            self.c[who],
            "post",
            ORD,
            {"request_line": request["lines"][0]["id"], "source": source, "qty": str(qty), **more},
        )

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
    assert send(lab.c["sk_lkm"], "post", f"{ORD}{order['id']}/dispatch/", {}).status_code == 400  # a carrier is needed
    waiting = lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)}).json()
    assert waiting["stage"] == "WAITING_DISPATCH"  # the Store In-Charge switch is on
    lab.approve(order["id"], lab.ssae_lkm)
    sent = lab.get(order["id"]).json()
    assert (
        sent["stage"] == "IN_TRANSIT" and sent["challan_no"].startswith("CH") and sent["gate_pass_no"].startswith("GP")
    )
    assert (
        lab.on_hand(lab.lkm) == D(300)
        and StockTransfer.objects.get(pk=TransferOrderInfo.objects.get().transfer_id).reference_no == sent["challan_no"]
    )
    done = lab.go(order["id"], "receive", "sk_cml", {"qty_received": "200"}).json()
    assert done["stage"] == "RECEIVED" and done["shortage_qty"] == 0
    assert lab.on_hand(lab.cml) == D(200)
    assert StockTransfer.objects.get().state == TransferState.RECEIVED


def test_the_in_charge_may_dispatch_without_a_second_approval(org, lab):
    order = lab.made(100)
    done = lab.go(order["id"], "dispatch", "ssae_lkm", {"carrier": str(lab.man.pk)}).json()
    assert done["stage"] == "IN_TRANSIT"


def test_a_refused_release_puts_the_order_back(org, lab):
    order = lab.made(100)
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
    instance = ApprovalInstance.objects.get(document_id=order["id"], status="PENDING")
    engine.act(lab.ssae_lkm, org, instance.pk, "REJECT", "not today")
    again = lab.get(order["id"]).json()
    assert again["stage"] == "ORDERED" and again["note"] == "not today" and lab.on_hand(lab.lkm) == D(500)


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
    lab.incharge_off("FNI")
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
def test_a_shortage_goes_up_the_damage_chain_and_is_written_off(org, lab):
    lab.incharge_off()
    order = lab.made(200)
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
    assert lab.go(order["id"], "receive", "sk_cml", {"qty_received": "170"}).status_code == 400  # a reason is needed
    res = lab.go(order["id"], "receive", "sk_cml", {"qty_received": "170", "shortage_reason": "পথে হারিয়েছে"}).json()
    assert res["stage"] == "SHORTAGE" and res["shortage_qty"] == 30 and res["qty_received"] == 170
    assert lab.on_hand(lab.cml) == D(170) and lab.on_hand(lab.lkm) == D(300)
    assert lab.on_hand(lab.lkm, "IN_TRANSIT") + lab.on_hand(lab.cml, "IN_TRANSIT") == D(30)
    with pytest.raises(PermissionDeniedError):
        lab.approve(order["id"], lab.ssae_lkm)  # the AEN/SAEN of the giving store answers, nobody before them
    lab.approve(order["id"], lab.aen)
    closed = lab.get(order["id"]).json()
    assert closed["stage"] == "CLOSED"
    assert lab.on_hand(lab.lkm, "IN_TRANSIT") + lab.on_hand(lab.cml, "IN_TRANSIT") == D(0)
    assert StockTransfer.objects.get().state == TransferState.CLOSED


def test_nothing_arrives_at_all(org, lab):
    lab.incharge_off()
    order = lab.made(50)
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
    res = lab.go(order["id"], "receive", "sk_cml", {"qty_received": "0", "shortage_reason": "গাড়ি আসেনি"}).json()
    assert res["stage"] == "SHORTAGE" and res["shortage_qty"] == 50 and lab.on_hand(lab.cml) == D(0)


def test_more_than_was_sent_cannot_be_received(org, lab):
    lab.incharge_off()
    order = lab.made(50)
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
    res = lab.go(order["id"], "receive", "sk_cml", {"qty_received": "60"})
    assert res.status_code == 422 and res.json()["error"]["details"][0]["code"] == "over_received"
    assert (
        lab.go(order["id"], "receive", "sk_lkm", {"qty_received": "50"}).status_code == 404
    )  # the sender cannot receive


def test_inspection_off_has_no_team_step(org, lab):
    lab.incharge_off()
    order = lab.made(50)
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
    assert order["inspection_required"] is False
    assert lab.go(order["id"], "inspection/team", "ssae_cml", {"team": [str(lab.checker.pk)]}).status_code == 409


def test_inspection_on_holds_the_receipt_until_the_report_is_approved(org, lab):
    lab.incharge_off()
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    order = lab.made(200)
    assert order["inspection_required"] is True
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
    pending = lab.go(order["id"], "receive", "sk_cml", {"qty_received": "200"})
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
            {"result": "PARTIAL", "report": "কিছু বাঁকা", "accepted_qty": "200"},
        ).status_code
        == 400
    )
    sent = lab.go(
        order["id"],
        "inspection/report",
        "ssae_cml",
        {"result": "PARTIAL", "report": "কিছু বাঁকা", "accepted_qty": "150"},
    )
    assert sent.status_code == 200 and sent.json()["inspection"]["status"] == "SUBMITTED"
    assert lab.go(order["id"], "receive", "sk_cml", {"qty_received": "150"}).status_code == 422  # not approved yet
    assert lab.go(order["id"], "inspection/approve", "aen").json()["inspection"]["status"] == "APPROVED"
    assert (
        lab.go(order["id"], "receive", "sk_cml", {"qty_received": "160", "shortage_reason": "x"}).status_code == 422
    )  # above what was accepted
    done = lab.go(order["id"], "receive", "sk_cml", {"qty_received": "150", "shortage_reason": "বাঁকা"}).json()
    assert done["stage"] == "RECEIVED" and done["shortage_qty"] == 0 and done["qty_returned"] == 50  # the 50 went back


def test_the_report_carries_files_that_its_approver_opens(org, lab):
    lab.incharge_off()
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    order = lab.made(40)

    def attach(client):
        photo = SimpleUploadedFile("photo.pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n", "application/pdf")
        body = {"owner_type": "br_transfer.inspection", "owner_id": order["id"], "file": photo}
        return client.post("/api/v1/attachments/", body, format="multipart").status_code

    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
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
    lab.incharge_off()
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    before = lab.on_hand(lab.lkm)
    order = lab.made(40)
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
    lab.go(order["id"], "inspection/team", "ssae_cml", {"team": [str(lab.checker.pk)]})
    lab.go(order["id"], "inspection/report", "ssae_cml", {"result": "REJECTED", "report": "সব নষ্ট"})
    assert lab.go(order["id"], "inspection/approve", "aen").status_code == 200
    assert lab.go(order["id"], "receive", "sk_cml", {"qty_received": "1", "shortage_reason": "x"}).status_code == 422
    done = lab.go(order["id"], "receive", "sk_cml", {"qty_received": "0"}).json()
    assert done["stage"] == "RETURNED" and done["qty_returned"] == 40 and done["shortage_qty"] == 0
    assert lab.on_hand(lab.lkm) == before  # back where it left from
    assert not ApprovalInstance.objects.filter(document_id=order["id"], status="PENDING").exists()  # no write-off


def test_a_partly_accepted_consignment_returns_the_refused_part_and_writes_off_only_a_real_shortage(org, lab):
    lab.incharge_off()
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    before = lab.on_hand(lab.lkm)
    order = lab.made(100)
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
    lab.go(order["id"], "inspection/team", "ssae_cml", {"team": [str(lab.checker.pk)]})
    lab.go(order["id"], "inspection/report", "ssae_cml", {"result": "PARTIAL", "report": "x", "accepted_qty": "70"})
    lab.go(order["id"], "inspection/approve", "aen")
    done = lab.go(order["id"], "receive", "sk_cml", {"qty_received": "60", "shortage_reason": "পথে হারিয়েছে"}).json()
    assert done["qty_returned"] == 30 and done["shortage_qty"] == 10 and done["stage"] == "SHORTAGE"
    assert lab.on_hand(lab.lkm) == before - 100 + 30


@pytest.mark.setting("br.transfer.inspect_approver_posts")
def test_who_approves_an_inspection_report_comes_from_master_settings(org, lab):
    lab.incharge_off()
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    order = lab.made(40)
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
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

    lab.incharge_off()
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    order = lab.made(40)
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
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

    lab.incharge_off()
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    RolePermission.objects.create(
        role=Role.objects.get(code="AEN-CML"), permission=Permission.objects.get(code="br.transfer.inspect")
    )
    settings_selectors.bump_version()
    order = lab.made(40)
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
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
    lab.incharge_off()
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
    from apps.br_transfer import services

    for fn in (services.receive, services.order, services.dispatch, services.approve_report, services.cancel):
        assert hasattr(fn, "__wrapped__"), fn.__name__
    assert not hasattr(services._is_zero, "__wrapped__")


def test_core_transfer_routes_are_closed_to_store_staff_and_the_br_steps_still_work(org, lab):
    """D-BR-037: SK and SSAE hold no core dispatch/receive permission, so a BR transfer cannot be moved around BR's
    checks through core's own routes. The BR steps post as the system actor."""
    lab.incharge_off()
    order = lab.made(50)
    core_id = TransferOrderInfo.objects.get(pk=order["id"]).transfer_id
    for who in ("sk_lkm", "ssae_lkm"):
        res = lab.c[who].post(f"/api/v1/stock-transfers/{core_id}/dispatch/", {}, format="json")
        assert res.status_code == 403, (who, res.status_code)
    sent = lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
    assert sent.status_code == 200 and sent.json()["stage"] == "IN_TRANSIT"
    res = lab.c["sk_cml"].post(f"/api/v1/stock-transfers/{core_id}/receive/", {}, format="json")
    assert res.status_code == 403
    assert lab.go(order["id"], "receive", "sk_cml", {"qty_received": "50"}).json()["stage"] == "RECEIVED"


def test_a_carrier_from_another_store_is_refused(org, lab):
    lab.incharge_off()

    def person(code, mobile):
        return Employee.objects.create(
            organization=org, name_bn="X", name_en="X", office=Office.objects.get(organization=org, key=f"SSAE/WAY-{code}"),
            mobile=mobile, email=f"{mobile}@example.test", staff_type="OTHER",
            designation=Designation.objects.get(organization=org, code="OPERATOR"),
        )  # fmt: skip

    stranger, receiving = person("FNI", "01711000098"), person("CML", "01711000097")
    order = lab.made(20)
    res = lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(stranger.pk)})
    assert res.status_code == 400 and res.json()["error"]["details"][0]["field"] == "carrier"
    assert (
        lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(receiving.pk)}).status_code == 200
    )  # one of the two stores


def test_the_order_wording_is_in_bangla_digits(org, lab):
    order = lab.made(200)
    text = order["order_text_bn"]
    assert "২০০" in text and not any(c in text for c in "0123456789")


def test_the_officer_who_ordered_hears_of_the_receipt_and_of_a_shortage(org, lab):
    from apps.br_comms.models import Delivery

    order = lab.made(100)
    lab.go(order["id"], "dispatch", "ssae_lkm", {"carrier": str(lab.man.pk)})
    lab.go(order["id"], "receive", "sk_cml", {"qty_received": "60", "shortage_reason": "lost"})
    for code in ("br.transfer.received", "br.transfer.shortage"):
        got = list(
            Delivery.objects.filter(event_code=code).values_list("recipient_kind", "recipient__username", "status")
        )
        assert Delivery.objects.filter(event_code=code, recipient=lab.aen).exists(), (code, got)


def test_a_refused_shortage_can_be_sent_up_again_with_a_new_reason(org, lab):
    """D-BR-052: the order stays in SHORTAGE after a refusal; the receiver resubmits once nothing is waiting."""
    lab.incharge_off()
    order = lab.made(200)
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})
    lab.go(order["id"], "receive", "sk_cml", {"qty_received": "170", "shortage_reason": "lost"})
    assert (
        lab.go(order["id"], "shortage-resubmit", "sk_cml", {"shortage_reason": "again"}).status_code == 409
    )  # waiting
    instance = ApprovalInstance.objects.filter(document_id=order["id"], status="PENDING").get()
    engine.act(lab.aen, org, instance.pk, "REJECT", "need the police report")
    assert lab.get(order["id"]).json()["stage"] == "SHORTAGE"
    assert lab.go(order["id"], "shortage-resubmit", "sk_cml", {"shortage_reason": " "}).status_code == 400
    again = lab.go(order["id"], "shortage-resubmit", "sk_cml", {"shortage_reason": "police report no. 12"})
    assert again.status_code == 200, again.json()
    lab.approve(order["id"], lab.aen)
    assert lab.get(order["id"]).json()["stage"] == "CLOSED"
    assert lab.go(order["id"], "shortage-resubmit", "sk_cml", {"shortage_reason": "x"}).status_code == 409


def test_the_monitoring_posts_read_transfers_but_cannot_act_on_them(org, lab):
    """5.2: DG/ADG/CE/ACE hold `br.transfer.view`: list and detail, no step."""
    lab.incharge_off()
    order = lab.made(50)
    adg = client_for(holder(org, "ADG-INFRA-HQ"), org)
    listed = send(adg, "get", ORD)
    assert listed.status_code == 200 and [r["id"] for r in listed.json()["results"]] == [order["id"]]
    assert send(adg, "get", f"{ORD}{order['id']}/").status_code == 200
    assert send(adg, "post", f"{ORD}{order['id']}/dispatch/", {"carrier": str(lab.man.pk)}).status_code == 403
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


def test_the_waiting_dispatch_and_the_report_reach_the_people_who_answer(org, lab):
    """Chrome walk 6: the In-Charge read "damage report submitted", and nobody heard of a submitted report."""
    lab.set("br.enforce.inspection_transfer", True)
    lab.set("br.inspection.min_value", 0)
    order = lab.order(lab.request(200), 200).json()
    lab.go(order["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)})

    def told(code, person):
        return Delivery.objects.filter(event_code=code, recipient=person, channel="IN_APP").first()

    asked = told("br.transfer.dispatch_waiting", lab.ssae_lkm)
    assert asked and asked.link == f"/br/approvals?id={order['id']}"
    assert told("br.damage.submitted", lab.ssae_lkm) is None
    about = send(lab.c["ssae_lkm"], "get", f"/approvals/{order['id']}/").json()  # the message opens it
    assert about["lines"][0]["item_code"] == lab.cml.item.code and "200" in about["detail_en"]
    assert send(lab.c["ssae_cml"], "get", f"/approvals/{order['id']}/").status_code == 404

    lab.approve(order["id"], lab.ssae_lkm)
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
    lab.go(order["id"], "dispatch", "ssae_lkm", {"carrier": str(lab.man.pk)})
    assert lab.go(order["id"], "receive", "sk_cml", {"qty_received": "20"}).status_code == 200
    assert told.count() == 1 and pk in told.get().link
