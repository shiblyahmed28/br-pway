"""4.7: physical audit: a frozen snapshot, counts, differences with reasons, approval, one adjustment equal to the
differences."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D

import pytest
from django.db.models import Sum

from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_store.models import AuditSheet
from apps.br_store.tests.test_direct_out import CML, World
from apps.inventory.models import InventoryBalance, InventoryMovement, InventoryTransaction
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db

AUD = "/audits/"


@pytest.fixture
def w(org):
    world = World(org, build_store(org))
    world.stock(1000)
    return world


def on_hand(w, pool="IMP", grade="NEW"):
    rows = InventoryBalance.objects.filter(
        warehouse=w.store.office.warehouse,
        item=w.store.item,
        status__code="AVAILABLE",
        pool__code=pool,
        grade__code=grade,
    )
    return sum((r.on_hand for r in rows), D(0))


def start(w, **more):
    return send(w.sk, "post", AUD, {"office": CML, "team": "SSAE, SK", **more})


def count(w, pk, counted, reason="গণনায় পাওয়া"):
    sheet = send(w.sk, "get", f"{AUD}{pk}/").json()
    row = next(x for x in sheet["lines"] if x["pool"] == "IMP" and x["grade"] == "NEW")
    return send(
        w.sk, "post", f"{AUD}{pk}/counts/", {"lines": [{"line": row["id"], "counted": counted, "reason": reason}]}
    )


def test_start_freezes_the_system_quantity_and_numbers_the_sheet(org, w):
    res = start(w)
    assert res.status_code == 201, res.json()
    sheet = res.json()
    assert sheet["stage"] == "COUNTING" and sheet["ref_no"].startswith("PV")
    row = next(x for x in sheet["lines"] if x["pool"] == "IMP" and x["grade"] == "NEW")
    assert D(row["system"]) == D(1000) and row["counted"] is None and row["moved"] is False
    assert start(w).status_code == 400  # one open audit per store and category
    assert start(w, pool="SAR").status_code == 400  # no stock in that category: nothing to count


def test_a_count_with_a_difference_posts_only_after_approval_and_equals_it(org, w):
    pk = start(w).json()["id"]
    assert count(w, pk, "990").status_code == 200
    assert send(w.sk, "post", f"{AUD}{pk}/submit/").json()["stage"] == "WAITING"
    assert on_hand(w) == D(1000)  # nothing is posted before the approval
    w.approve(pk, w.incharge)
    w.approve(pk, w.aen)
    done = send(w.sk, "get", f"{AUD}{pk}/").json()
    assert done["stage"] == "POSTED" and on_hand(w) == D(990)
    sheet = AuditSheet.objects.get(pk=pk)
    assert InventoryTransaction.objects.get(source_doc_id=sheet.adjustment_id).txn_type == "AUDIT_ADJUSTMENT"
    moves = InventoryMovement.objects.filter(txn__source_doc_id=sheet.adjustment_id)
    assert [m.qty_delta for m in moves] == [D(-10)]  # exactly the difference, nothing else


def test_a_surplus_is_booked_in(org, w):
    pk = start(w).json()["id"]
    count(w, pk, "1007")
    send(w.sk, "post", f"{AUD}{pk}/submit/")
    w.approve(pk, w.incharge)
    w.approve(pk, w.aen)
    assert on_hand(w) == D(1007)


def test_only_changed_lines_post(org, w):
    w.stock(40, "SAR")
    pk = start(w).json()["id"]
    sheet = send(w.sk, "get", f"{AUD}{pk}/").json()
    rows = [
        (
            {"line": x["id"], "counted": x["system"], "reason": ""}
            if x["pool"] == "SAR"
            else {"line": x["id"], "counted": "995", "reason": "ক্ষয়"}
        )
        for x in sheet["lines"]
    ]
    send(w.sk, "post", f"{AUD}{pk}/counts/", {"lines": rows})
    assert send(w.sk, "get", f"{AUD}{pk}/").json()["difference_count"] == 1
    send(w.sk, "post", f"{AUD}{pk}/submit/")
    w.approve(pk, w.incharge)
    w.approve(pk, w.aen)
    assert on_hand(w, "SAR") == D(40) and on_hand(w) == D(995)


def test_a_clean_count_closes_without_approval(org, w):
    pk = start(w).json()["id"]
    count(w, pk, "1000", reason="")
    done = send(w.sk, "post", f"{AUD}{pk}/submit/").json()
    assert done["stage"] == "POSTED"
    assert AuditSheet.objects.get(pk=pk).adjustment_id is None and on_hand(w) == D(1000)


def test_an_uncounted_line_is_left_alone_and_nothing_counted_cannot_be_sent(org, w):
    pk = start(w).json()["id"]
    assert send(w.sk, "post", f"{AUD}{pk}/submit/").status_code == 400


def test_a_difference_needs_a_reason(org, w):
    pk = start(w).json()["id"]
    count(w, pk, "990", reason="")
    res = send(w.sk, "post", f"{AUD}{pk}/submit/")
    assert res.status_code == 400 and "১টি পার্থক্যের কারণ নেই" in res.content.decode()  # BUG-220: Bangla digits


def test_the_snapshot_is_not_changed_by_later_postings_and_the_sheet_warns(org, w):
    pk = start(w).json()["id"]
    w.stock(50)  # stock arrives while the team counts
    sheet = send(w.sk, "get", f"{AUD}{pk}/").json()
    row = next(x for x in sheet["lines"] if x["pool"] == "IMP")
    assert D(row["system"]) == D(1000)  # still what it was when the count started
    assert row["moved"] is True and D(row["current"]) == D(1050) and sheet["moved_count"] == 1


def test_found_stock_can_be_added_to_the_sheet(org, w):
    pk = start(w).json()["id"]
    body = {
        "lines": [
            {"item": str(w.store.item.pk), "pool": "IMP", "grade": "SH", "counted": "12", "reason": "পাওয়া গেছে"}
        ]
    }
    assert send(w.sk, "post", f"{AUD}{pk}/counts/", body).status_code == 200
    send(w.sk, "post", f"{AUD}{pk}/submit/")
    w.approve(pk, w.incharge)
    w.approve(pk, w.aen)
    assert on_hand(w, "IMP", "SH") == D(12)


def test_rejection_posts_nothing_and_cancel_works(org, w):
    pk = start(w).json()["id"]
    count(w, pk, "900")
    send(w.sk, "post", f"{AUD}{pk}/submit/")
    w.approve(pk, w.incharge, "REJECT", "recount")
    got = send(w.sk, "get", f"{AUD}{pk}/").json()
    assert got["stage"] == "REJECTED" and got["note"] == "recount" and on_hand(w) == D(1000)
    again = send(w.sk, "post", f"{AUD}{start(w).json()['id']}/cancel/").json()
    assert again["stage"] == "CANCELLED"


def test_counts_are_checked_and_locked_after_submit(org, w):
    pk = start(w).json()["id"]
    assert count(w, pk, "abc").status_code == 400
    assert count(w, pk, "-5").status_code == 400
    count(w, pk, "990")
    send(w.sk, "post", f"{AUD}{pk}/submit/")
    assert count(w, pk, "100").status_code == 409


def test_the_count_sheet_prints_as_a_pdf(org, w):
    pk = start(w).json()["id"]
    res = w.sk.get(f"/api/v1/br{AUD}{pk}/sheet/")
    assert res.status_code == 200 and res["Content-Type"] == "application/pdf" and res.content.startswith(b"%PDF")


def test_a_counted_sheet_prints_with_the_counts_the_difference_and_the_reason(org, w):
    """4.7: the sheet is not only a blank form: once counted it carries what was found."""
    from apps.br_store import audit_print
    from apps.br_store.models import AuditSheet

    pk = start(w).json()["id"]
    blank = audit_print.html(AuditSheet.objects.get(pk=pk))
    assert "গণনায় পাওয়া" not in blank
    assert count(w, pk, "995", reason="ক্ষয়").status_code == 200
    page = audit_print.html(AuditSheet.objects.get(pk=pk))
    assert "৯৯৫" in page and "-৫" in page and "ক্ষয়" in page  # counted, the difference (995 - 1000), the reason


def test_audits_are_office_bound(org, w):
    pk = start(w).json()["id"]
    other = client_for(holder(org, "SK-LKM"), org)
    for method, url in (
        ("get", f"{AUD}{pk}/"),
        ("post", f"{AUD}{pk}/counts/"),
        ("post", f"{AUD}{pk}/submit/"),
        ("post", f"{AUD}{pk}/cancel/"),
        ("get", f"{AUD}{pk}/sheet/"),
    ):
        assert send(other, method, url, {"lines": []} if method == "post" else None).status_code == 404, url
    assert send(other, "get", AUD).json()["results"] == []
    assert send(other, "post", AUD, {"office": CML}).status_code == 404
    assert send(client_for(w.aen, org), "get", AUD).status_code == 403


def test_a_waiting_sheet_can_be_cancelled_and_a_send_back_opens_it_again(org, w):
    pk = start(w).json()["id"]
    count(w, pk, "990")
    send(w.sk, "post", f"{AUD}{pk}/submit/")
    assert send(w.sk, "post", f"{AUD}{pk}/cancel/").json()["stage"] == "CANCELLED"
    assert on_hand(w) == D(1000)
    pk = start(w).json()["id"]
    count(w, pk, "990")
    send(w.sk, "post", f"{AUD}{pk}/submit/")
    w.approve(pk, w.incharge, "RETURN", "recount please")
    got = send(w.sk, "get", f"{AUD}{pk}/").json()
    assert got["stage"] == "SENT_BACK" and got["note"] == "recount please" and on_hand(w) == D(1000)


def test_a_count_on_a_line_whose_stock_moved_cannot_be_sent(org, w):
    pk = start(w).json()["id"]
    count(w, pk, "990")
    w.stock(50)  # stock arrived after the count started: the difference would be wrong
    res = send(w.sk, "post", f"{AUD}{pk}/submit/")
    assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == "stock_moved"
    assert on_hand(w) == D(1050)


def test_the_approvers_are_told_when_a_count_with_differences_is_sent(org, w):
    from unittest import mock

    pk = start(w).json()["id"]
    count(w, pk, "990")
    with mock.patch("apps.br_store.services_audit.emit") as emit:
        send(w.sk, "post", f"{AUD}{pk}/submit/")
    assert emit.call_args.args[0] == "br.audit.submitted"
    assert emit.call_args.kwargs["context"]["approver_user_ids"]  # the engine's waiting approvers


def test_a_count_of_the_incharge_goes_to_the_aen(org, w):
    """CO-203: it was refused, as nobody else could give the In-Charge step."""
    ssae = client_for(w.incharge, org)
    pk = send(ssae, "post", AUD, {"office": CML, "team": "SSAE"}).json()["id"]
    row = next(
        x for x in send(ssae, "get", f"{AUD}{pk}/").json()["lines"] if x["pool"] == "IMP" and x["grade"] == "NEW"
    )
    lines = {"lines": [{"line": row["id"], "counted": "990", "reason": "কম"}]}
    assert send(ssae, "post", f"{AUD}{pk}/counts/", lines).status_code == 200
    assert send(ssae, "post", f"{AUD}{pk}/submit/").json()["stage"] == "WAITING"
    w.approve(pk, w.aen)
    assert on_hand(w) == D(990)


def test_a_count_that_nobody_can_answer_is_not_sent(org, w):
    from unittest import mock

    from core.common.exceptions import UnprocessableError

    pk = start(w).json()["id"]
    count(w, pk, "990")
    refusal = UnprocessableError("too few", message_bn="কম", code="no_approver")
    with mock.patch("apps.br_store.rulebook.engine.submit", side_effect=refusal):
        res = send(w.sk, "post", f"{AUD}{pk}/submit/")
    assert res.status_code == 422 and res.json()["error"]["code"] == "no_approver"
    assert "SSAE → AEN/SAEN" in res.json()["error"]["message"]  # it names the posts that are empty
    assert send(w.sk, "get", f"{AUD}{pk}/").json()["stage"] == "COUNTING"  # nothing half-sent


def test_the_database_allows_one_open_count_per_store_and_category(org, w):
    """review 4 N2 / D-BR-066: the partial unique index backs the service check."""
    from django.db import IntegrityError, transaction

    first = AuditSheet.objects.get(pk=start(w).json()["id"])
    with pytest.raises(IntegrityError), transaction.atomic():
        AuditSheet.objects.create(
            organization=first.organization,
            office=first.office,
            pool=first.pool,
            ref_no="DUP-1",
            started_at=first.started_at,
        )


# ---------------------------------------------------------------- CO-216: less is found than is free
def posted_count(w, counted):
    pk = start(w).json()["id"]
    assert count(w, pk, counted, "পাওয়া যায়নি").status_code == 200
    assert send(w.sk, "post", f"{AUD}{pk}/submit/").status_code == 200
    w.approve(pk, w.incharge)
    w.approve(pk, w.aen)
    return send(w.sk, "get", f"{AUD}{pk}/").json()


def test_a_shortage_larger_than_the_free_stock_ends_the_newest_holds(org, w):
    """1000 lie in the store, 600 and then 300 are held for two moves: only 100 are free, 250 are missing."""
    from apps.br_store.tests.test_move import move
    from apps.inventory.models import StockReservation

    first, second = move(w, "600").json()["id"], move(w, "300").json()["id"]
    done = posted_count(w, "750")
    assert done["stage"] == "POSTED" and on_hand(w) == D(750)
    assert [(x["id"], x["type"]) for x in done["released"]] == [(second, "br.pool_move")]
    held = StockReservation.objects.filter(state="ACTIVE").values_list("source_doc_id", flat=True)
    assert {str(x) for x in held} == {first}  # the older paper keeps its stock
    w.approve(first, w.aen)
    assert on_hand(w) == D(150) and on_hand(w, "SAR") == D(600)


def test_a_shortage_inside_the_free_stock_leaves_the_holds_alone(org, w):
    from apps.br_store.tests.test_move import move

    pk = move(w, "600").json()["id"]
    done = posted_count(w, "900")
    assert done["released"] == [] and on_hand(w) == D(900)
    w.approve(pk, w.aen)
    assert on_hand(w, "SAR") == D(600)


def test_rails_are_printed_in_feet_and_inches(org, w):
    from apps.br_store.audit_print import html

    unit = w.store.item.base_uom
    unit.display_format = "ft-in"
    unit.save()
    pk = start(w).json()["id"]
    assert count(w, pk, "712′-6″").status_code == 200
    text = html(AuditSheet.objects.get(pk=pk))
    assert "১০০০′-০″" in text and "৭১২′-৬″" in text and "-২৮৭′-৬″" in text and "712′" not in text


def held_from_before(w, qty):
    """Unused items as they came back before 13.7."""
    line = replace(w.store.line(qty), to_status_id=w.store.statuses["RETURNED"].pk)
    w.store.post("RECEIPT", line)


def returned(w):
    rows = InventoryBalance.objects.filter(warehouse=w.store.office.warehouse, status__code="RETURNED")
    return rows.aggregate(t=Sum("on_hand"))["t"] or 0


@pytest.mark.parametrize(("found", "left"), [(3, 2), (5, 0), (8, 0)])
def test_items_that_came_back_before_13_7_become_free_when_a_count_finds_them(org, w, found, left):
    """CO-253: they lay in the state "returned", from which nobody could issue."""
    held_from_before(w, 5)
    before = on_hand(w)
    posted_count(w, int(before) + found)
    assert on_hand(w) == before + found
    assert returned(w) == left  # in the book once, not twice
