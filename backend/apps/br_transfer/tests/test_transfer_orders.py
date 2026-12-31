# ruff: noqa: E501
"""13.6: several items on one order and one challan, who orders between which stores, a request that is passed on, the
stock that is always somewhere, and a store that is not live yet."""

from __future__ import annotations

import random
from decimal import Decimal as D
from itertools import combinations

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.br_comms.models import Delivery
from apps.br_items.tests.world import build_store
from apps.br_org.approvals import ancestor
from apps.br_org.models import BrRoleProfile, Office
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_reports import challan
from apps.br_transfer import services_who
from apps.br_transfer.models import TransferOrderInfo, TransferRequest
from apps.br_transfer.tests.test_transfer import AVAIL, ORD, REQ, Lab
from apps.inventory.models import InventoryBalance
from apps.workflow.models import ApprovalInstance
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db
CML, LKM = "SSAE/WAY-CML", "SSAE/WAY-LKM"


class Many(Lab):
    """Laksam has three items to spare, Cumilla needs all three."""

    def __init__(self, org):
        super().__init__(org)
        self.items = [self.cml.item]
        for name in ("Bolt", "Clip"):
            self.items.append(build_store(org, key=LKM, name=name).item)
        for item, qty in zip(self.items, (500, 300, 200), strict=True):
            self.stock(item, qty)

    def stock(self, item, qty):
        self.lkm.item, before = item, self.lkm.item
        self.lkm.receive(qty)
        self.lkm.item = before

    def ask_for(self, *qty, who="sk_cml"):
        lines = [{"item": str(i.pk), "pool": "IMP", "grade": "NEW", "qty": str(q)} for i, q in zip(self.items, qty, strict=False)]  # fmt: skip
        res = send(self.c[who], "post", REQ, {"office": CML, "reason": "ট্র্যাক মেরামত", "lines": lines})
        assert res.status_code == 201, res.json()
        return res.json()

    def order_all(self, request, *qty, who="aen", source=LKM, **more):
        of = {x["item"]: x["id"] for x in request["lines"]}
        lines = [{"request_line": of[str(i.pk)], "qty": str(q)} for i, q in zip(self.items, qty, strict=False)]
        client = self.c[who] if isinstance(who, str) else who
        return send(client, "post", ORD, {"request": request["id"], "source": source, "lines": lines, **more})

    def on_the_way(self, *qty):
        made = self.order_all(self.ask_for(*qty), *qty)
        assert made.status_code == 201, made.json()
        left = self.leave(made.json()["id"])
        assert left.status_code == 200, left.json()
        return left.json()

    def stock_of(self, item):
        """Where the item is: `(usable in either store, on the way)`."""
        rows = InventoryBalance.objects.filter(item=item, warehouse__in=[self.cml.office.warehouse_id, self.lkm.office.warehouse_id])  # fmt: skip
        by = {"AVAILABLE": D(0), "IN_TRANSIT": D(0)}
        for row in rows.select_related("status"):
            by[row.status.code] += row.on_hand
        return by["AVAILABLE"], by["IN_TRANSIT"]


@pytest.fixture
def many(org):
    return Many(org)


# ---------------------------------------------------------------- one order, one challan, several items
def test_an_order_with_three_items_prints_one_challan_and_one_gate_pass_with_three_lines(org, many):
    """CO-201."""
    order = many.on_the_way(20, 30, 40)
    info = TransferOrderInfo.objects.get()
    assert [x["qty"] for x in order["lines"]] == [20, 30, 40] and order["challan_no"] and order["gate_pass_no"]
    for kind in ("challan", "gate_pass"):
        data = challan.challan_for_transfer(info, kind)
        assert [x["name"] for x in data["lines"]] == [i.name_bn for i in many.items]
        page = challan.html(data, "http://x/v")
        assert all(i.name_bn in page for i in many.items)
    assert send(many.c["sk_cml"], "get", f"/docs/transfer/{info.pk}/challan.pdf").content.startswith(b"%PDF")
    assert "৩" in order["order_text_bn"]
    assert [many.stock_of(i) for i in many.items] == [(480, 20), (270, 30), (160, 40)]
    done = many.go(order["id"], "receive", "sk_cml", many.count(order["id"], 20, 30, 40)).json()
    assert done["stage"] == "RECEIVED" and [many.stock_of(i) for i in many.items] == [(500, 0), (300, 0), (200, 0)]
    assert not ApprovalInstance.objects.filter(document_id=order["id"]).exists()  # all correct: nobody approves


def test_the_challan_names_who_ordered_and_whose_code_let_it_go(org, many):
    many.on_the_way(20)
    info = TransferOrderInfo.objects.get()
    data = challan.challan_for_transfer(info)
    assert "আদেশদাতা" in data["remarks"] and "সহকারী প্রকৌশলী" in data["remarks"]
    assert info.resolver_office.name_bn in data["remarks"] and info.order_text_bn in data["remarks"]


def test_one_short_line_waits_and_the_others_are_stock_at_once(org, many):
    order = many.on_the_way(20, 30, 40)
    missing = many.count(order["id"], 20, (25, 2, "৩টি কম, ২টি ভাঙা"), 40)
    assert many.go(order["id"], "receive", "sk_cml", {"lines": missing["lines"][:2]}).status_code == 400  # count each
    done = many.go(order["id"], "receive", "sk_cml", missing).json()
    assert done["stage"] == "SHORTAGE"
    assert [many.stock_of(i) for i in many.items] == [(500, 0), (295, 5), (200, 0)]
    about = send(many.c["aen"], "get", f"/approvals/{order['id']}/").json()
    assert [x["item_code"] for x in about["lines"]] == [many.items[1].code]  # only what is to decide
    many.approve(order["id"], many.aen)
    assert many.stock_of(many.items[1]) == (295, 0) and many.get(order["id"]).json()["stage"] == "CLOSED"


def test_an_order_takes_only_lines_of_its_request_and_each_once(org, many):
    request, other = many.ask_for(20, 30), many.ask_for(5)
    line = {"request_line": other["lines"][0]["id"], "qty": "5"}
    body = {"request": request["id"], "source": LKM}
    assert send(many.c["aen"], "post", ORD, {**body, "lines": [line]}).status_code == 400
    mine = {"request_line": request["lines"][0]["id"], "qty": "5"}
    assert send(many.c["aen"], "post", ORD, {**body, "lines": [mine, mine]}).status_code == 400
    assert not TransferOrderInfo.objects.exists() and many.stock_of(many.items[0]) == (500, 0)
    first = many.order_all(request, 20, 10)  # a part of the second item
    assert first.status_code == 201
    assert send(many.c["aen"], "get", f"{REQ}{request['id']}/").json()["status"] == "PARTLY_ORDERED"
    assert many.go(first.json()["id"], "cancel", "aen").json()["stage"] == "CANCELLED"
    assert send(many.c["aen"], "get", f"{REQ}{request['id']}/").json()["status"] == "OPEN"


def test_the_stock_is_always_somewhere(org, many):
    """Both stores plus "on the way" are the starting total through every step; only an approved difference leaves."""
    rng = random.Random(136)
    total = dict(zip(many.items, (D(500), D(300), D(200)), strict=True))

    def check():
        for item in many.items:
            usable, moving = many.stock_of(item)
            assert usable + moving == total[item], (item.code, usable, moving)
            assert usable >= 0 and moving >= 0

    for _ in range(12):
        qty = [rng.randint(1, 15) for _ in range(rng.randint(1, 3))]
        request = many.ask_for(*qty)
        order = many.order_all(request, *qty).json()
        check()
        if rng.random() < 0.2:
            many.go(order["id"], "cancel", "aen")
            check()
            continue
        assert many.leave(order["id"]).status_code == 200
        check()
        said = []
        for q in qty:
            good = rng.randint(0, q) if rng.random() < 0.5 else q
            damaged = rng.randint(0, q - good)
            said.append((good, damaged, "গণনায় কম" if good < q else ""))
        done = many.go(order["id"], "receive", "sk_cml", many.count(order["id"], *said)).json()
        check()
        lost = [q - s[0] for q, s in zip(qty, said, strict=True)]
        assert done["stage"] == ("SHORTAGE" if any(lost) else "RECEIVED")
        if any(lost):
            many.approve(order["id"], many.aen)
            for item, gone in zip(many.items, lost, strict=False):
                total[item] -= gone
            check()


# ---------------------------------------------------------------- who orders
def test_who_orders_between_any_two_of_the_49_stores(org):
    stores = list(Office.objects.filter(organization=org, level__is_store=True).select_related("level"))
    assert len(stores) == 49
    up = {s.pk: [ancestor(s, x) for x in ("SUBDIV", "DIV", "ZONE")] for s in stores}
    posts: tuple[str, ...]
    seen = {"AEN": 0, "DEN": 0, "CE": 0, "other zone": 0}
    for a, b in combinations(stores, 2):
        for source, dest in ((a, b), (b, a)):
            orderer = found(services_who.who_orders(source, dest))
            (sub, div, zone), (sub2, div2, zone2) = up[source.pk], up[dest.pk]
            if sub == sub2:
                case, expected, posts = "AEN", sub, ("AEN", "SAEN")
            elif div == div2:
                case, expected, posts = "DEN", div, ("DEN",)
            elif zone == zone2:
                case, expected, posts = "CE", zone, ("CE", "ACE")
            else:  # the zone that sends
                case, expected, posts = "other zone", zone, ("CE", "ACE")
            assert (orderer.office, orderer.posts) == (expected, posts), (source.key, dest.key)
            seen[case] += 1
    assert all(seen.values()) and sum(seen.values()) == 49 * 48


def across(org, dest, wanted):
    """A store whose transfers to `dest` are ordered by an office of this level (and in another zone for WEST)."""
    zone = ancestor(dest, "ZONE")
    for store in Office.objects.filter(organization=org, level__is_store=True, warehouse__isnull=False).order_by("key"):
        if store == dest:
            continue
        orderer = found(services_who.who_orders(store, dest))
        same = ancestor(store, "ZONE") == zone
        if (wanted == "WEST" and not same) or (same and orderer.office.level.code == wanted):
            return store, orderer
    raise AssertionError(wanted)


def chief(org, zone):
    return holder(org, found(BrRoleProfile.objects.filter(office=zone, post="CE").first()).role.code)


@pytest.mark.parametrize("wanted", ["DIV", "ZONE", "WEST"])
def test_a_request_is_passed_on_until_the_officer_over_both_stores_orders(org, many, wanted):
    dest = many.cml.office
    source, orderer = across(org, dest, wanted)
    build_store(org, key=source.key)
    keeper = many.lkm.office
    many.lkm.office = source
    many.lkm.location = found(source.warehouse).locations.first()
    many.lkm.item = many.items[0]
    many.lkm.receive(100)
    many.lkm.office = keeper
    officer = many.c["den"] if wanted == "DIV" else client_for(chief(org, orderer.office), org)
    east = client_for(chief(org, found(ancestor(dest, "ZONE"))), org) if wanted == "WEST" else officer
    request = many.ask_for(60)
    refused = many.order_all(request, 60, source=source.key)
    assert refused.status_code == 403
    if wanted == "WEST":
        assert send(officer, "get", f"{REQ}{request['id']}/").status_code == 404  # not asked yet: not theirs to see
    # each officer passes it on to the next one
    way = {"DIV": [], "ZONE": [many.c["den"]], "WEST": [many.c["den"], east]}[wanted]
    for client in [many.c["aen"], *way]:
        seen = send(client, "get", f"{REQ}{request['id']}/").json()
        assert seen["next"], seen
        passed = send(client, "post", f"{REQ}{request['id']}/pass-on/")
        assert passed.status_code == 200, passed.json()
        assert send(client, "post", f"{REQ}{request['id']}/pass-on/").status_code == 403  # it waits for the next now
    assert found(TransferRequest.objects.get().passed_to) == orderer.office
    if wanted == "WEST":
        shown = send(officer, "get", f"{AVAIL}?item={many.items[0].pk}&grade=NEW&qty=1&for_office={CML}")
        assert [r["office"] for r in shown.json()["results"] if r["may_order"]] == [source.key]
        assert send(officer, "post", f"{REQ}{request['id']}/pass-on/").status_code == 409  # nobody is left to ask
    done = many.order_all(request, 60, who=officer, source=source.key)
    assert done.status_code == 201, done.json()
    assert done.json()["ordered_by_role"] == orderer.posts[0]
    remarks = challan.challan_for_transfer(TransferOrderInfo.objects.get())["remarks"]
    assert orderer.office.name_bn in remarks and "সহকারী প্রকৌশলী" in remarks  # everybody who passed it on, too


def test_the_officer_over_both_stores_orders_and_not_the_one_above(org, many):
    request = many.ask_for(20)
    assert many.order_all(request, 20, who="den").status_code == 403  # Laksam and Cumilla have one AEN/SAEN
    assert many.order_all(request, 20, who="aen").status_code == 201


def test_only_the_officer_it_waits_for_passes_a_request_on_and_the_next_one_hears_of_it(org, many):
    request = many.ask_for(20)
    path = f"{REQ}{request['id']}/pass-on/"
    assert (
        send(many.c["den"], "post", path).status_code == 403 and send(many.c["sk_cml"], "post", path).status_code == 403
    )
    assert send(client_for(holder(org, "AEN-FNI"), org), "post", path).status_code == 404
    assert send(many.c["aen"], "post", path).json()["asked"]["posts"] == ["DEN"]
    assert Delivery.objects.filter(event_code="br.transfer.requested", recipient=many.den).exists()
    assert send(many.c["sk_cml"], "get", f"{REQ}{request['id']}/").json()["next"] is None  # no button for the store
    send(many.c["aen"], "post", f"{REQ}{request['id']}/reject/", {"reason": "নেই"})
    assert send(many.c["den"], "post", path).status_code == 409


# ---------------------------------------------------------------- a store that is not live
def test_a_transfer_to_a_store_that_is_not_live_ends_with_the_signed_challan(org, many):
    order = many.on_the_way(20, 30)
    Office.objects.filter(pk=many.cml.office.pk).update(status="PREPARING")
    assert many.get(order["id"], "sk_lkm").json()["closes_by_paper"] is True
    late = many.go(order["id"], "receive", "sk_cml", many.count(order["id"], 20, 30))
    assert late.status_code == 422 and late.json()["error"]["code"] == "store_not_live"
    assert many.go(order["id"], "close-paper", "sk_lkm").status_code == 400  # no paper yet

    def attach(client):
        paper = SimpleUploadedFile(
            "signed.pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n", "application/pdf"
        )
        body = {"owner_type": "br_transfer.order", "owner_id": order["id"], "file": paper}
        return client.post("/api/v1/attachments/", body, format="multipart").status_code

    assert attach(many.c["sk_cml"]) == 404 and attach(many.c["sk_lkm"]) == 201
    assert many.go(order["id"], "close-paper", "sk_cml").status_code == 404  # the sending store closes it
    done = many.go(order["id"], "close-paper", "sk_lkm").json()
    assert (
        done["stage"] == "CLOSED"
        and done["closed_by_paper"] is True
        and [p["name"] for p in done["papers"]] == ["signed.pdf"]
    )
    # its opening stock will count them on the shelf: here they leave the books
    assert [many.stock_of(i) for i in many.items[:2]] == [(480, 0), (270, 0)]
    assert attach(many.c["sk_lkm"]) >= 400
    assert many.go(order["id"], "close-paper", "sk_lkm").status_code == 409


def test_a_live_store_counts_and_is_not_closed_with_a_paper(org, many):
    order = many.on_the_way(20)
    assert order["closes_by_paper"] is False
    assert many.go(order["id"], "close-paper", "sk_lkm").status_code == 409


def test_a_store_that_is_not_live_sends_nothing(org, many):
    request = many.ask_for(20)
    Office.objects.filter(key=LKM).update(status="PREPARING")
    rows = send(many.c["aen"], "get", f"{AVAIL}?item={many.items[0].pk}&grade=NEW&qty=1").json()["results"]
    assert LKM not in [r["office"] for r in rows]
    assert many.order_all(request, 20).status_code == 404


def asked_for(many, client, key=CML):
    line = {"item": str(many.items[0].pk), "pool": "IMP", "grade": "NEW", "qty": "20"}
    return send(client, "post", REQ, {"office": key, "reason": "নতুন স্টোরের প্রথম মালামাল", "lines": [line]})


def test_the_officer_writes_the_request_of_a_store_that_is_not_live_and_a_live_one_asks_for_itself(org, many):
    """CO-254: a store that is not live has no users yet."""
    offered = lambda who: [r["key"] for r in send(many.c[who], "get", "/transfer-stores/").json()]  # noqa: E731
    assert asked_for(many, many.c["aen"]).status_code == 404 and CML not in offered("aen")  # live: not the officer
    assert offered("sk_cml") == [CML]
    Office.objects.filter(key=CML).update(status="PROPOSED")
    assert offered("aen") == [CML] and offered("den") == [CML]
    assert send(many.c["aen"], "get", "/transfer-stores/").json()[0]["live"] is False
    assert offered("sk_lkm") == [LKM] and asked_for(many, many.c["sk_lkm"]).status_code == 404  # not their store
    stranger = client_for(holder(org, "AEN-FNI"), org)
    assert asked_for(many, stranger).status_code == 404
    made = asked_for(many, many.c["aen"])
    assert made.status_code == 201, made.json()
    request = made.json()
    assert request["asked"]["posts"] == ["AEN", "SAEN"] and request["office"]["key"] == CML
    order = many.order_all(request, 20).json()  # the code of the sending SSAE is still needed
    assert many.go(order["id"], "dispatch", "sk_lkm", {"codes": {}}).status_code == 409
    left = many.leave(order["id"]).json()
    assert left["stage"] == "IN_TRANSIT" and left["closes_by_paper"] is True
    Office.objects.filter(key=CML).update(status="CLOSED")
    assert offered("aen") == [] and asked_for(many, many.c["aen"]).status_code == 404


def test_a_request_the_den_writes_waits_for_the_den_and_goes_on_from_there(org, many):
    Office.objects.filter(key=CML).update(status="PREPARING")
    request = asked_for(many, many.c["den"]).json()
    assert request["asked"]["posts"] == ["DEN"] and request["next"]["key"]
    assert send(many.c["aen"], "post", f"{REQ}{request['id']}/pass-on/").status_code == 403


def test_who_only_looks_writes_no_request(org, many):
    Office.objects.filter(key=CML).update(status="PREPARING")
    viewer = client_for(holder(org, found(BrRoleProfile.objects.filter(post="DG").first()).role.code), org)
    assert send(viewer, "get", "/transfer-stores/").status_code == 403
    assert asked_for(many, viewer).status_code == 403


def test_an_absent_officer_writes_no_request(org, many, monkeypatch):
    """The post counts, not only the right: `holders` leaves out who is away."""
    Office.objects.filter(key=CML).update(status="PREPARING")
    monkeypatch.setattr(services_who.holders, "holders", lambda *a, **k: [])
    assert asked_for(many, many.c["aen"]).status_code == 404
