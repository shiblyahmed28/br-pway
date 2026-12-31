"""4.8: the current stock (six states, flags, scope, export) and the approvals inbox."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from apps.br_items.models import ReorderLevel
from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import send
from apps.br_store.tests.test_direct_out import CML, World
from apps.br_store.tests.test_move import damage
from apps.inventory.models import StockPool
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db

STOCK, INBOX = "/stock/", "/approvals/inbox/"


@pytest.fixture
def w(org):
    world = World(org, build_store(org))
    world.stock(1000)
    world.set("br.enforce.incharge_damage", True)  # two steps, to see a paper go from one to the other
    return world


def rows(client, query=""):
    res = send(client, "get", f"{STOCK}{query}")
    assert res.status_code == 200, res.json()
    return res.json()


def mine(w, data):
    return [x for x in data["results"] if x["item"] == str(w.store.item.pk)]


def test_the_six_states_are_shown_apart_and_add_up(org, w):
    damage(w, "50")  # blocked at once
    data = rows(w.sk)
    assert {"IMP", "SAR"} <= {p["code"] for p in data["pools"]} and {"NEW", "US"} <= {g["code"] for g in data["grades"]}
    row = mine(w, data)[0]
    assert D(row["unrestricted"]) == D(950) and D(row["blocked"]) == D(50) and D(row["on_hand"]) == D(1000)
    assert D(row["reserved"]) == 0 and D(row["quality"]) == 0 and D(row["returns"]) == 0 and D(row["in_transfer"]) == 0
    assert row["office"] == CML and row["pool"] == "IMP" and row["grade"] == "NEW"
    assert D(data["totals"]["on_hand"]) >= D(1000)


def test_reserved_stock_comes_out_of_the_free_column(org, w):
    doc = w.create(100)
    w.go(doc["id"], "submit")
    row = mine(w, rows(w.sk))[0]
    assert D(row["reserved"]) == D(100) and D(row["unrestricted"]) == D(900)


def test_filters_and_the_reorder_and_empty_flags(org, w):
    pool = StockPool.objects.get(organization=org, code="IMP")
    ReorderLevel.objects.create(organization=org, item=w.store.item, pool=pool, office=None, level=D(2000))
    row = mine(w, rows(w.sk))[0]
    assert row["below_reorder"] is True and D(row["reorder_level"]) == D(2000) and row["out_of_stock"] is False
    assert mine(w, rows(w.sk, "?below_reorder=true"))
    assert not mine(w, rows(w.sk, "?out_of_stock=true"))
    assert not mine(w, rows(w.sk, "?pool=SAR"))
    assert not mine(w, rows(w.sk, "?grade=US"))
    assert mine(w, rows(w.sk, f"?q={w.store.item.code}"))
    assert not mine(w, rows(w.sk, "?q=zzzz-nothing"))
    assert not mine(w, rows(w.sk, "?gauge=BG"))  # the item has no gauge


def test_a_store_sees_only_itself_and_a_subdivision_its_own_stores(org, w):
    lkm = build_store(org, key="SSAE/WAY-LKM", name="Laksam item")
    lkm.receive(5)
    far = build_store(org, key="SSAE/WAY-DA", name="Dhaka item")
    far.receive(7)
    aen = client_for(w.aen, org)
    data = rows(aen)
    assert {x["office"] for x in data["results"]} == {"SSAE/WAY-CML", "SSAE/WAY-LKM"}  # Laksam + Cumilla only
    assert {o["key"] for o in data["offices"]} == {"SSAE/WAY-CML", "SSAE/WAY-LKM"}
    assert rows(aen, "?office=SSAE/WAY-DA")["results"] == []  # asking for a store out of reach adds nothing
    assert {x["office"] for x in rows(aen, "?office=SSAE/WAY-LKM")["results"]} == {"SSAE/WAY-LKM"}
    assert {x["office"] for x in rows(w.sk)["results"]} == {"SSAE/WAY-CML"}


def test_the_stock_exports_to_excel_and_pdf(org, w):
    xlsx = w.sk.get(f"/api/v1/br{STOCK}export/")
    assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"
    pdf = w.sk.get(f"/api/v1/br{STOCK}export/?fmt=pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_the_selector_applies_the_same_scope(org, w):
    from apps.br_store import selectors_stock

    assert selectors_stock.stock_view(w.aen, org, selectors_stock.StockFilters(offices=["SSAE/WAY-DA"])) == []


# ---------------------------------------------------------------- the inbox
def test_the_inbox_lists_what_waits_for_the_caller_and_the_caller_can_answer(org, w):
    pk = damage(w).json()["id"]
    data = send(client_for(w.incharge, org), "get", INBOX).json()
    row = next(x for x in data["results"] if x["document_id"] == pk)
    assert row["number"] == ""  # an unposted document has none; the English working title is not shown
    assert row["type"] == "br_damage" and row["office"] == CML and "ভেঙে" in row["detail_bn"]
    assert row["why"]["step"] == 1 and row["waiting_minutes"] >= 0 and data["counts"]["br_damage"] >= 1
    assert not [x for x in send(w.sk, "get", INBOX).json()["results"] if x["document_id"] == pk]  # not the keeper's
    assert not [
        x for x in send(client_for(w.aen, org), "get", INBOX).json()["results"] if x["document_id"] == pk
    ]  # not yet the AEN's
    done = send(
        client_for(w.incharge, org), "post", f"/approvals/{row['id']}/act/", {"action": "APPROVE", "comment": "ok"}
    )
    assert done.status_code == 200, done.json()
    again = [x for x in send(client_for(w.aen, org), "get", INBOX).json()["results"] if x["document_id"] == pk]
    assert again and again[0]["why"]["step"] == 2  # now it is the AEN's turn
    assert send(w.sk, "post", f"/approvals/{row['id']}/act/", {"action": "APPROVE"}).status_code in (403, 404)


def test_the_inbox_shows_the_over_limit_child_of_a_split_issue(org, w):
    w.limit()
    other = build_store(org, name="Other item")
    other.receive(300)
    doc = w.create(700, extra_lines=[{"item": str(other.item.pk), "pool": "IMP", "grade": "NEW", "qty": "40"}])
    child = w.go(doc["id"], "submit").json()["children"][0]
    got = send(client_for(w.aen, org), "get", INBOX).json()
    assert [x["type"] for x in got["results"] if x["document_id"] == child] == ["br_direct_out_tier"]
    assert send(client_for(w.aen, org), "get", f"{INBOX}?type=br_damage").json()["results"] == []


def test_a_rejection_through_the_inbox_closes_the_document(org, w):
    pk = damage(w).json()["id"]
    row = next(x for x in send(client_for(w.incharge, org), "get", INBOX).json()["results"] if x["document_id"] == pk)
    send(client_for(w.incharge, org), "post", f"/approvals/{row['id']}/act/", {"action": "REJECT", "comment": "no"})
    assert send(w.sk, "get", f"/damage/{pk}/").json()["stage"] == "REJECTED"
    assert send(w.sk, "post", f"/approvals/{row['id']}/act/", {"action": "NOPE"}).status_code == 400


@pytest.mark.setting("br.stock.over_sanction_warn")
def test_a_line_above_its_sanctioned_scale_is_flagged_unless_the_warning_is_off(org, w):
    from apps.br_items.models import BrItemProfile

    BrItemProfile.objects.update_or_create(
        item=w.store.item, organization=org, defaults={"sanction_scale_default": D(1)}
    )
    assert mine(w, rows(w.sk))[0]["over_sanction"] is True  # any stock is above a scale of 1
    BrItemProfile.objects.filter(item=w.store.item).update(sanction_scale_default=D(10**9))
    assert mine(w, rows(w.sk))[0]["over_sanction"] is False
    BrItemProfile.objects.filter(item=w.store.item).update(sanction_scale_default=D(1))
    w.set("br.stock.over_sanction_warn", False)
    assert mine(w, rows(w.sk))[0]["over_sanction"] is False


def test_the_batched_scale_and_level_lookups_equal_the_one_by_one_selectors(org, w, django_assert_max_num_queries):
    from apps.br_items import selectors as item_selectors
    from apps.br_items.models import BrItemProfile

    pool = StockPool.objects.get(organization=org, code="IMP")
    BrItemProfile.objects.update_or_create(
        item=w.store.item, organization=org, defaults={"sanction_scale_default": D(700)}
    )
    ReorderLevel.objects.create(organization=org, item=w.store.item, pool=pool, office=None, level=D(300))
    ReorderLevel.objects.create(organization=org, item=w.store.item, pool=pool, office=w.store.office, level=D(120))
    scale_of = item_selectors.scale_lookup({w.store.item.pk}, {w.store.office.pk})
    level_of = item_selectors.level_lookup({w.store.item.pk})
    assert scale_of(w.store.item.pk, w.store.office.pk) == item_selectors.sanction_scale(
        w.store.item.pk, w.store.office.pk
    )
    assert level_of(w.store.item.pk, pool.pk, w.store.office.pk) == D(120)  # the store's own row wins
    assert level_of(w.store.item.pk, pool.pk, None) == D(300)  # the default for all stores
    assert level_of(w.store.item.pk, pool.pk, w.store.office.pk) == item_selectors.reorder_level(
        w.store.item.pk, pool.pk, w.store.office.pk
    )
    with django_assert_max_num_queries(40):  # the stock view no longer asks per row
        rows(w.sk)


def test_the_inbox_costs_the_same_queries_for_one_row_or_many(org, w):
    """review 4 N3: the detail lines are read per type, not per row."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    damage(w, n="5")
    ssae = client_for(w.incharge, org)

    def cost():
        with CaptureQueriesContext(connection) as ctx:
            rows = send(ssae, "get", INBOX).json()["results"]
        return len(ctx), len(rows)

    one_cost, one = cost()
    for n in ("6", "7", "8"):
        damage(w, n=n)
    many_cost, many = cost()
    assert many == one + 3 and many_cost <= one_cost + 2, (one_cost, many_cost)
    assert all("ভেঙে" in r["detail_bn"] for r in send(ssae, "get", INBOX).json()["results"])


def test_an_approver_reads_the_document_before_answering(org, w):
    """Chrome walk 6: "View" of a waiting stock-in or issue led to a page that does not exist."""
    pk = damage(w, n="5").json()["id"]
    ssae = client_for(w.incharge, org)
    about = send(ssae, "get", f"/approvals/{pk}/")
    assert about.status_code == 200, about.json()
    body = about.json()
    assert [(x["item_code"], D(str(x["qty"]))) for x in body["lines"]] == [(w.store.item.code, D(5))]
    assert body["facts"][0]["key"] == "reason" and body["link"] == f"/br/approvals?id={pk}"
    assert send(ssae, "get", f"/approvals/{body['id']}/").json()["document_id"] == pk  # by the approval too
    assert send(w.sk, "get", f"/approvals/{pk}/").status_code == 404  # it does not wait for the keeper


def test_every_later_step_tells_its_approver_with_a_link(org, w, django_capture_on_commit_callbacks):
    """Chrome walk 6: the AEN, second in the chain, was never told; core wrote in half English to a made-up address."""
    from apps.br_comms.models import Delivery
    from apps.br_store import approval_notices
    from core.notifications.models import NotificationDelivery

    approval_notices.connect()  # another test may have cleared the bus
    with django_capture_on_commit_callbacks(execute=True):
        pk = damage(w).json()["id"]
    notices = Delivery.objects.filter(event_code="br.approval.next_step")
    assert not notices.exists()  # the first step was told by br.damage.submitted
    ssae = client_for(w.incharge, org)
    row = next(x for x in send(ssae, "get", INBOX).json()["results"] if x["document_id"] == pk)
    with django_capture_on_commit_callbacks(execute=True):
        assert send(ssae, "post", f"/approvals/{row['id']}/act/", {"action": "APPROVE"}).status_code == 200
    told = notices.filter(channel="IN_APP")
    assert w.aen.pk in set(told.values_list("recipient_id", flat=True)) and w.incharge.pk not in set(
        told.values_list("recipient_id", flat=True)
    )
    message = told.get(recipient=w.aen)
    assert message.link == f"/br/approvals?id={pk}" and w.store.item.code in message.body
    assert not NotificationDelivery.objects.filter(event_type="approval.requested", status="QUEUED").exists()


def test_a_document_of_two_items_never_adds_their_quantities() -> None:
    """800 clips and 350 liners were shown as "1150" of the first item. Two places of one item do add up."""
    from types import SimpleNamespace as Row

    from apps.br_store.selectors_inbox import _lines_text

    def line(code: str, qty: int) -> Row:
        return Row(item=Row(code=code), qty=D(qty))

    bangla, english = _lines_text([line("CLIP", 500), line("CLIP", 300), line("LINER", 350)], "km 298")  # type: ignore[misc]
    assert english == "CLIP · 800 · 1 more · km 298"
    assert bangla == "CLIP · ৮০০ · আরও ১টি · km 298"
    assert _lines_text([line("CLIP", 800)], "km 298") == ("CLIP · ৮০০ · km 298", "CLIP · 800 · km 298")


def test_the_inbox_names_the_sender_in_both_languages(org, w):
    """BUG-219: the Bangla page showed the account name, which is in English."""
    person = w.man  # an employee with a Bangla and an English name
    person.user = w.keeper
    person.save()
    damage(w, "50")
    incharge = client_for(w.incharge, org)
    row = send(incharge, "get", INBOX).json()["results"][0]
    assert person.name_bn and (row["requester_bn"], row["requester_en"]) == (person.name_bn, person.name_en)
    shown = send(incharge, "get", f"/approvals/{row['id']}/").json()
    assert shown["requester_bn"] == person.name_bn
