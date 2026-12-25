"""9.2: what the phone app of a requester reads, and unused items asked back from the phone."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from apps.br_comms.models import Delivery, PushDevice
from apps.br_items.models import ItemOfficeSetting, ReorderLevel
from apps.br_org.models import Employee
from apps.br_org.tests.test_api import error_code, send
from apps.br_org.tests.test_scope import holder
from apps.br_store.models import BrReqIssue, BrReturn, BrReturnRequest
from apps.br_store.tests.test_direct_out import CML
from apps.br_store.tests.test_requisitions import R, approved, make, on_hand, sent, step, w  # noqa: F401  (fixture)
from core.organizations.tests.fixtures import client_for
from core.settings_registry import services as settings_services

pytestmark = pytest.mark.django_db


def read(client, path):
    res = send(client, "get", path)
    assert res.status_code == 200, res.content
    return res.json()


def collected(w):  # noqa: F811
    """12 of 20 approved, handed out and collected (the code step is tested in test_requisitions)."""
    from django.utils import timezone

    pk = approved(w)
    assert step(w.sk, pk, "issue").status_code == 200
    BrReqIssue.objects.filter(requisition=pk).update(ready_at=timezone.now(), collected_at=timezone.now())
    return pk


def me(w):  # noqa: F811
    Employee.objects.filter(pk=w.man.pk).update(user=w.req)


def test_the_home_page_shows_what_is_ready_first_and_the_persons_gang(org, w):  # noqa: F811
    me(w)
    sent(w, "3")
    pk = approved(w)
    before = read(w.rc, "/m/home/")
    assert before["ready"] == [] and before["active"] == 2 and before["office"]["key"] == CML
    step(w.sk, pk, "issue")
    step(w.sk, pk, "ready")
    assert [x["id"] for x in read(w.rc, "/requisitions/?mine=1&tab=active")["results"]][-1:] and before["active"] == 2
    body = read(w.rc, "/m/home/")
    assert [x["id"] for x in body["ready"]] == [pk] and body["ready"][0]["handing"] == "READY"
    assert body["ready"][0]["items_en"] == [w.store.item.name_en] and body["active"] == 2
    assert body["gang"]["number"] == w.gang.number and body["person"]["name_en"] == w.man.name_en


def test_a_collected_requisition_is_finished_and_the_store_does_not_see_it_as_its_own(org, w):  # noqa: F811
    pk = collected(w)
    assert read(w.rc, "/requisitions/?mine=1&tab=active")["results"] == []
    done = read(w.rc, "/requisitions/?mine=1&tab=finished")
    assert [x["id"] for x in done["results"]] == [pk] and done["results"][0]["handing"] == "COLLECTED"
    assert done["counts"]["active"] == 0 and done["counts"]["finished"] == 1
    assert read(w.sk, "/requisitions/?mine=1")["results"] == [] and read(w.sk, "/requisitions/")["count"] == 1


def test_a_requester_reads_a_level_and_never_a_quantity_unless_the_setting_allows_it(org, w):  # noqa: F811
    from apps.inventory.models import InventoryBalance

    row = read(w.rc, "/m/items/")["results"][0]
    assert row["code"] == w.store.item.code and row["level"] == "IN" and row["qty"] is None
    pool = InventoryBalance.objects.filter(item=w.store.item, on_hand__gt=0).first().pool
    ReorderLevel.objects.filter(item=w.store.item, pool=pool).delete()
    ReorderLevel.objects.create(organization=org, item=w.store.item, pool=pool, office=None, level=D(5000))
    assert read(w.rc, "/m/items/")["results"][0]["level"] == "LOW"
    doc = make(w, w.rc)
    assert doc["lines"][0]["free"] is None  # the detail does not tell either
    assert step(w.rc, doc["id"], "submit").json()["lines"][0]["free"] is None
    assert float(read(w.sk, f"{R}{doc['id']}/")["lines"][0]["free"]) == 2000
    settings_services.set_value(w.admin, "br.mobile.show_qty", True, organization=org)
    assert float(read(w.rc, "/m/items/")["results"][0]["qty"]) == 2000


def test_items_are_searched_by_name_and_group_and_a_switched_off_item_is_left_out(org, w):  # noqa: F811
    item = w.store.item
    form = read(w.rc, "/m/form/")
    group = form["groups"][0]["code"]
    assert [x["id"] for x in read(w.rc, f"/m/items/?q={item.code}&group={group}")["results"]] == [str(item.pk)]
    assert read(w.rc, "/m/items/?group=NOPE")["results"] == [] and read(w.rc, "/m/items/?q=zzz")["results"] == []
    ItemOfficeSetting.objects.update_or_create(
        organization=org, item=item, office=w.store.office, defaults={"is_enabled": False}
    )
    assert str(item.pk) not in [x["id"] for x in read(w.rc, "/m/items/")["results"]]


def test_the_form_offers_the_own_gang_without_phone_numbers(org, w):  # noqa: F811
    me(w)
    form = read(w.rc, "/m/form/")
    assert form["me"] == str(w.man.pk) and form["gang"] == str(w.gang.pk)
    assert str(w.man.pk) in [x["id"] for x in form["collectors"]] and "mobile" not in form["collectors"][0]
    assert form["line_sides"] == ["Up", "Down", "Yard"] and form["work_types"]


def test_a_requester_cannot_read_another_store(org, w):  # noqa: F811
    for path in ("items", "form"):
        assert send(w.rc, "get", f"/m/{path}/?office=SSAE/WAY-LKM").status_code == 404
    other = client_for(holder(org, "REQ-LKM"), org)
    pk = sent(w)
    assert send(other, "get", f"{R}{pk}/").status_code == 404
    assert read(other, "/m/home/")["office"]["key"] == "SSAE/WAY-LKM" and read(other, "/m/home/")["active"] == 0


def test_the_person_a_requisition_was_written_for_can_follow_it(org, w):  # noqa: F811
    me(w)
    doc = make(w, w.sk, via="OFFICE", requester=str(w.man.pk))
    assert send(w.rc, "get", f"{R}{doc['id']}/").status_code == 404  # a draft is the writer's
    step(w.sk, doc["id"], "submit")
    assert read(w.rc, f"{R}{doc['id']}/")["office_name_en"] == w.store.office.name_en
    assert read(w.rc, "/m/home/")["active"] == 1
    assert step(w.rc, doc["id"], "cancel").status_code in (403, 404)  # following is not changing


def test_unused_items_are_asked_back_and_booked_when_the_store_accepts(
    org, w, django_capture_on_commit_callbacks  # noqa: F811
):
    pk = collected(w)
    assert float(read(w.rc, "/m/returnable/")["results"][0]["can_return"]) == 12
    with django_capture_on_commit_callbacks(execute=True):
        res = step(w.rc, pk, "return-request", line_no=1, qty="5", reason="বেশি ছিল")
    assert res.status_code == 201 and res.json()["state"] == "WAITING" and not BrReturn.objects.exists()
    assert Delivery.objects.filter(event_code="br.req.return_requested").exists()
    assert float(read(w.rc, "/m/returnable/")["results"][0]["can_return"]) == 7
    assert error_code(step(w.rc, pk, "return-request", line_no=1, qty="8")) == "validation_error"
    row = read(w.sk, "/return-requests/?state=WAITING")["results"][0]
    done = send(w.sk, "post", f"/return-requests/{row['id']}/accept/", {"grade": "SH"})
    assert done.status_code == 200 and done.json()["state"] == "ACCEPTED"
    assert BrReturn.objects.get().qty == D(5) and on_hand(w, "RETURNED") == D(5)
    assert send(w.sk, "post", f"/return-requests/{row['id']}/accept/", {"grade": "SH"}).status_code == 409
    assert float(read(w.rc, "/m/returnable/")["results"][0]["can_return"]) == 7


def test_the_store_may_refuse_and_only_the_store_answers(org, w):  # noqa: F811
    pk = collected(w)
    asked = step(w.rc, pk, "return-request", line_no=1, qty="2").json()["id"]
    assert send(w.rc, "post", f"/return-requests/{asked}/accept/", {"grade": "SH"}).status_code == 403
    away = client_for(holder(org, "SK-LKM"), org)
    assert send(away, "post", f"/return-requests/{asked}/accept/", {"grade": "SH"}).status_code == 404
    assert read(away, "/return-requests/")["results"] == []
    assert send(w.sk, "post", f"/return-requests/{asked}/refuse/", {}).status_code == 400
    done = send(w.sk, "post", f"/return-requests/{asked}/refuse/", {"comment": "ব্যবহৃত মাল"})
    assert done.json()["state"] == "REFUSED" and not BrReturn.objects.exists()
    assert read(w.rc, f"{R}{pk}/")["return_requests"][0]["comment"] == "ব্যবহৃত মাল"


def test_nothing_can_be_asked_back_before_it_was_collected_or_by_somebody_else(org, w):  # noqa: F811
    pk = approved(w)
    step(w.sk, pk, "issue")
    assert step(w.rc, pk, "return-request", line_no=1, qty="1").status_code == 409
    assert step(w.sk, pk, "return-request", line_no=1, qty="1").status_code == 403
    assert BrReturnRequest.objects.count() == 0


def test_a_phone_is_registered_moved_and_forgotten(org, w):  # noqa: F811
    phone = {"token": "abc", "platform": "android"}
    assert send(w.rc, "post", "/m/devices/", phone).status_code == 201
    assert send(w.sk, "post", "/m/devices/", phone).status_code == 201
    assert PushDevice.objects.get().user_id != w.req.pk  # the phone belongs to who signed in last
    assert send(w.rc, "delete", "/m/devices/", phone).status_code == 204 and PushDevice.objects.count() == 1
    assert send(w.sk, "delete", "/m/devices/", phone).status_code == 204 and PushDevice.objects.count() == 0
    assert send(w.sk, "post", "/m/devices/", {}).status_code == 400


def test_a_scanned_label_finds_the_item_for_the_requester_and_the_keeper(org, w):  # noqa: F811
    from apps.inventory.services import identifiers

    label = {"target_type": "ITEM", "target_id": w.store.item.pk, "technology": "BARCODE", "value": "8901234567890"}
    identifiers.register(w.admin, org, label)
    assert [x["code"] for x in read(w.rc, "/m/items/?q=8901234567890")["results"]] == [w.store.item.code]
    assert [x["code"] for x in read(w.sk, "/direct-out/stock/?office=SSAE/WAY-CML&q=8901234567890")] == [
        w.store.item.code
    ]
    assert read(w.rc, "/m/items/?q=89012")["results"] == []  # a label is scanned whole


def test_stock_in_a_bay_that_a_requisition_cannot_use_is_out_of_stock(org, w):  # noqa: F811
    from apps.warehouses.models import Location
    from apps.warehouses.services import update_location

    for place in Location.objects.filter(warehouse=w.store.office.warehouse, is_pickable=True):
        update_location(None, place, {"is_pickable": False})
    row = next(x for x in read(w.rc, "/m/items/")["results"] if x["code"] == w.store.item.code)
    assert row["level"] == "OUT"
    assert float(read(w.sk, f"{R}{make(w, w.rc)['id']}/")["lines"][0]["free"]) == 0
