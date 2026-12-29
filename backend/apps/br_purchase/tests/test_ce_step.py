"""13.8: who starts a purchase requisition, when the CE decides too, what is suggested, and the age of each step."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal as D

import pytest
from django.utils import timezone

from apps.br_items.models import ReorderLevel
from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_purchase import selectors_low, selectors_steps
from apps.br_purchase.models import PurchaseRequisition
from apps.br_store.tests.test_direct_out import CML
from apps.workflow.models import ApprovalAction, ApprovalInstance
from core.organizations.tests.fixtures import client_for

from .test_purchase import PR, act, approved, draft, lines, receive, w

__all__ = ["w"]
pytestmark = pytest.mark.django_db

LOW = f"{PR}low-items/?office={CML}"
CHAIN = ["sub_division", "division"]


def steps_asked(pk):
    return [s["resolver"] for s in ApprovalInstance.objects.get(document_id=pk, status="PENDING").steps]


# ---------------------------------------------------------------- the CE step
@pytest.mark.parametrize(
    ("qty", "rate", "expected"),
    [
        ("100", "19999.99", CHAIN),
        ("100", "20000", CHAIN),  # at the amount: not above it
        ("100", "20000.01", [*CHAIN, "zone"]),
        ("1", None, [*CHAIN, "zone"]),  # nobody can say what it is worth
        ("1", "0", [*CHAIN, "zone"]),  # a rate of nothing is a missing rate
    ],
)
def test_the_ce_decides_above_the_amount_and_without_a_rate(org, w, qty, rate, expected):
    holder(org, "CE-E")
    made = draft(w, qty, rate)
    assert made["missing_rates"] == (1 if len(expected) == 3 and qty == "1" else 0)
    assert act(w.ssae, made["id"], "submit").status_code == 200
    assert steps_asked(made["id"]) == expected


def test_one_missing_rate_among_others_is_enough(org, w):
    holder(org, "CE-E")
    second = build_store(org, name="No rate").item
    both = [*lines(w), {"item": str(second.pk), "pool": "IMP", "qty": "2"}]
    made = send(w.ssae, "post", PR, {"office": CML, "justification": "x", "lines": both}).json()
    assert made["est_total"] == 5000 and made["missing_rates"] == 1 and made["lines"][1]["est_rate"] is None
    act(w.ssae, made["id"], "submit")
    assert steps_asked(made["id"])[-1] == "zone"


def test_the_ce_is_the_last_to_decide(org, w):
    ce = client_for(holder(org, "CE-E"), org)
    made = draft(w, "10", None)
    act(w.ssae, made["id"], "submit")
    act(w.aen_c, made["id"], "approve")
    assert act(ce, made["id"], "approve").status_code == 403  # not yet their turn
    waits = act(w.den_c, made["id"], "approve").json()
    assert waits["waiting"]["step"] == "zone"
    assert act(ce, made["id"], "approve").json()["status"] == "APPROVED_AWAITING_SUPPLY"


# ---------------------------------------------------------------- who starts it
def test_the_keeper_reads_but_does_not_start_one(org, w):
    made = draft(w)
    assert send(w.sk, "get", f"{PR}{made['id']}/").status_code == 200
    asked = {"office": CML, "justification": "x", "lines": lines(w)}
    assert send(w.sk, "post", PR, asked).status_code == 403
    assert send(w.sk, "patch", f"{PR}{made['id']}/", {"justification": "y"}).status_code == 403
    assert act(w.sk, made["id"], "submit").status_code == 403
    assert send(w.sk, "get", LOW).status_code == 403


# ---------------------------------------------------------------- what is suggested
def level(w, qty, item=None, office=True):
    store = w.store
    return ReorderLevel.objects.create(
        organization=store.org, item=item or store.item, pool=store.pool("IMP"),
        office=store.office if office else None, level=D(qty),
    )  # fmt: skip


def test_the_suggestion_is_three_months_of_use_plus_the_level_less_stock_and_asked(org, w):
    w.stock(1000)
    w.store.issue(900)
    level(w, 400)
    (row,) = send(w.ssae, "get", LOW).json()["results"]
    assert (row["stock"], row["reorder_level"], row["monthly_use"], row["asked"]) == (100, 400, 300, 0)
    assert row["suggested"] == 1200  # 900 + 400 - 100
    assert row["last_rate"] is None  # nobody has said what it costs: not guessed

    made = draft(w, "200", "50")
    assert send(w.ssae, "get", LOW).json()["results"][0]["suggested"] == 1200  # a draft asks nobody
    act(w.ssae, made["id"], "submit")
    assert send(w.ssae, "get", LOW).json()["results"][0]["suggested"] == 1000
    act(w.aen_c, made["id"], "approve", {"quantities": {"1": "150"}})
    assert send(w.ssae, "get", LOW).json()["results"][0]["asked"] == 150  # what is left after the cut
    act(w.den_c, made["id"], "approve")
    receive(w, made["no"], "50")
    (row,) = send(w.ssae, "get", LOW).json()["results"]
    assert (row["stock"], row["asked"], row["suggested"], row["last_rate"]) == (
        150,
        100,
        1050,
        25,
    )  # the rate on the receipt, not the estimate


def test_only_items_below_their_level_are_offered_and_old_use_does_not_count(org, w):
    w.stock(100)
    row = level(w, 100)
    assert selectors_low.low_items(org, w.store.office) == []  # at the level is enough
    row.level = D(101)
    row.save()
    assert [x["suggested"] for x in selectors_low.low_items(org, w.store.office)] == [1]
    never_held = build_store(org, name="Never held").item
    level(w, 5, never_held)
    level(w, 5, build_store(org, name="Level of all").item, office=False)  # never kept here: not this store's matter
    found = selectors_low.low_items(org, w.store.office)
    assert [(x["item"], x["suggested"]) for x in found] == [(str(never_held.pk), 5), (str(w.store.item.pk), 1)]


def test_the_suggestion_is_of_the_own_store_only(org, w):
    build_store(org, key="SSAE/WAY-FNI", name="Feni plate")
    outside = client_for(holder(org, "SSAE-FNI"), org)
    assert send(outside, "get", LOW).status_code == 404
    assert send(w.aen_c, "get", LOW).status_code == 403


# ---------------------------------------------------------------- the steps and their age
def back(model, days, **of):
    """The database keeps the time of a row itself, so a test moves it by hand."""
    model.objects.filter(**of).update(created_at=timezone.now() - timedelta(days=days))


def table(org, w):
    return {x["step"]: x for x in selectors_steps.ages(org, [w.store.office])}


def test_the_age_of_each_step_comes_from_the_stored_dates(org, w):
    made = draft(w)
    pk = made["id"]
    assert made["steps"] == [] and made["waiting"] is None
    act(w.ssae, pk, "submit")
    back(ApprovalInstance, 40, document_id=pk)
    got = send(w.ssae, "get", f"{PR}{pk}/").json()
    assert [(s["key"], s["state"], s["days"]) for s in got["steps"]] == [
        ("sent", "done", 0), ("sub_division", "now", 40), ("division", "next", None), ("supply", "next", None),
    ]  # fmt: skip
    assert got["waiting"]["step"] == "sub_division" and got["waiting"]["days"] == 40
    assert send(w.ssae, "get", PR).json()["results"][0]["waiting"]["days"] == 40
    assert table(org, w)["sub_division"]["to_90"] == 1 and table(org, w)["sub_division"]["value"] == 5000

    act(w.aen_c, pk, "approve", {"comment": "ঠিক আছে"})
    back(ApprovalAction, 35, instance__document_id=pk, step=0)
    act(w.den_c, pk, "approve")
    back(ApprovalAction, 31, instance__document_id=pk, step=1)
    got = send(w.ssae, "get", f"{PR}{pk}/").json()
    assert [(s["key"], s["state"], s["days"]) for s in got["steps"]] == [
        ("sent", "done", 0), ("sub_division", "done", 5), ("division", "done", 4), ("supply", "now", 31),
    ]  # fmt: skip
    assert got["steps"][1]["by_bn"] and got["steps"][1]["reason"] == "ঠিক আছে"
    receive(w, got["no"], "40")
    part = send(w.ssae, "get", f"{PR}{pk}/").json()
    assert part["status"] == "PARTLY_RECEIVED" and part["steps"][-1]["state"] == "part"  # it goes on waiting
    assert table(org, w)["supply"]["to_90"] == 1
    receive(w, got["no"], "60")
    done = send(w.ssae, "get", f"{PR}{pk}/").json()
    assert done["status"] == "CLOSED" and done["waiting"] is None
    assert (done["steps"][-1]["state"], done["steps"][-1]["days"]) == ("done", 31)
    assert PurchaseRequisition.objects.get(pk=pk).closed_at is not None
    assert all(row["to_30"] + row["to_90"] + row["over_90"] == 0 for row in table(org, w).values())


def test_each_age_has_its_column_and_an_unknown_value_is_not_guessed(org, w):
    holder(org, "CE-E")
    for days, rate in ((30, "50"), (31, "50"), (90, "50"), (91, None)):
        pk = draft(w, rate=rate)["id"]
        act(w.ssae, pk, "submit")
        back(ApprovalInstance, days, document_id=pk)
    row = table(org, w)["sub_division"]
    assert (row["to_30"], row["to_90"], row["over_90"]) == (1, 2, 1)
    assert row["value"] == 15000 and row["no_rate"] == 1


def test_sent_back_refused_and_stopped_steps(org, w):
    pk = draft(w)["id"]
    act(w.ssae, pk, "submit")
    sent_back = act(w.aen_c, pk, "send-back", {"comment": "দর নেই"}).json()
    assert [(s["key"], s["state"], s["reason"]) for s in sent_back["steps"]][-1] == (
        "sub_division",
        "stopped",
        "দর নেই",
    )
    again = act(w.ssae, pk, "submit").json()  # a new round starts anew
    assert [s["state"] for s in again["steps"]] == ["done", "now", "next", "next"]
    act(w.aen_c, pk, "reject", {"comment": "না"})
    assert PurchaseRequisition.objects.get(pk=pk).closed_at is not None
    stopped = act(w.den_c, approved(w)["id"], "close", {"reason": "লাগবে না"}).json()
    assert (stopped["steps"][-1]["key"], stopped["steps"][-1]["state"]) == ("supply", "stopped")
    assert stopped["steps"][-1]["reason"] == "লাগবে না" and stopped["steps"][-1]["by_bn"]


def test_a_reversed_receipt_opens_it_again(org, w):
    from apps.br_purchase import services as purchase_services
    from apps.br_store.models import BrReceiptInfo

    pr = approved(w)
    doc = receive(w, pr["no"], "100").json()
    row = PurchaseRequisition.objects.get(pk=pr["id"])
    assert row.status == "CLOSED" and row.closed_at is not None
    info = BrReceiptInfo.objects.get(document_id=doc["id"])
    purchase_services.on_receipt_undone(info, w.admin)
    row.refresh_from_db()
    assert row.status == "APPROVED_AWAITING_SUPPLY" and row.closed_at is None


def test_the_approval_page_names_missing_rates_and_shows_an_earlier_cut(org, w):
    holder(org, "CE-E")
    pk = draft(w, "100", None)["id"]
    act(w.ssae, pk, "submit")
    act(w.aen_c, pk, "approve", {"quantities": {"1": "60"}})
    row = send(w.den_c, "get", f"/approvals/{pk}/").json()
    assert row["lines"][0]["qty"] == 60
    fact = next(x for x in row["facts"] if x["key"] == "est_total")
    assert (fact["value_bn"], fact["value_en"]) == ("৳০.০০, দর নেই: ১টি মাল", "৳0.00, no rate: 1")
    assert "no rate: 1" in str(send(w.den_c, "get", "/approvals/inbox/").json())
