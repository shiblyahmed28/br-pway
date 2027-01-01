"""13.5: the real date of a stock in and a stock out, late entry, the balance of any past day, and which kind of stock
in asks whom."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal as D

import pytest
from django.utils import timezone

from apps.br_items.tests.world import build_store
from apps.br_org.models import Employee
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_reports import bre1730, lock
from apps.br_reports.models import MonthlyReturn, ReturnStatus
from apps.br_store import selectors_limits, services_dates
from apps.br_store.tests.test_direct_out import URL as OUT
from apps.br_store.tests.test_direct_out import World
from apps.br_store.tests.test_stock_in import IN, body, go, make, on_hand
from apps.inventory import selectors as inventory
from apps.inventory.models import InventoryMovement
from apps.inventory.services import posting
from core.common.exceptions import UnprocessableError, ValidationFailed
from core.common.seeding import as_of
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db

NOV_29, DEC_2 = date(2026, 11, 29), date(2026, 12, 2)
REASON = {"late_reason": "The papers came late"}


def at(day: date, hour: int = 11):
    return as_of(datetime(day.year, day.month, day.day, hour, tzinfo=bre1730.DHAKA))


def why(res):
    return res.json()["error"]["details"][0]["code"]


@pytest.fixture
def w(org):
    """The store had 100 on 20 November."""
    with at(date(2026, 11, 20)):
        world = World(org, build_store(org))
        world.stock(100)
    return world


def submitted(w, year, month):
    return MonthlyReturn.objects.create(
        organization=w.org, office=w.store.office, year=year, month=month, status=ReturnStatus.LOCKED,
        due_on=date(year, month, 28), drafted_at=timezone.now(), locked_at=timezone.now(),
    )  # fmt: skip


def received(w, day, qty="10", **kw):
    """Written by the keeper, checked by the SSAE and approved by the AEN."""
    doc = make(w, qty=qty, header={"received_on": day.isoformat()}, **kw)
    assert go(w, doc["id"], "submit").status_code == 200
    w.approve(doc["id"], w.incharge)
    w.approve(doc["id"], w.aen)
    return doc["id"]


def given(w, day, qty):
    res = send(w.sk, "post", OUT, {**w.body(qty), "real_date": day.isoformat(), **REASON})
    assert res.status_code == 201, res.json()
    return res.json()["id"]


def row(w, year, month):
    sections = bre1730.build_return(w.store.office, year, month).sections
    return next(r for s in sections if s.pool_code == "IMP" for r in s.rows)


# ---------------------------------------------------------------- BUG-204: the month it counts in
def test_received_in_november_and_entered_in_december_counts_in_november(org, w):
    with at(DEC_2):
        received(w, NOV_29)
        november, december = row(w, 2026, 11), row(w, 2026, 12)
    assert november.received == D(110) and november.closing == D(110)  # the 100 of the 20th and these 10
    assert december.opening == D(110) and december.received == 0
    assert "বিলম্বিত" not in " ".join(e.remark for e in november.receipts)
    move = InventoryMovement.objects.select_related("txn").get(qty_delta=10)
    assert move.counts_on == move.txn.real_date == NOV_29
    assert move.posted_at.astimezone(bre1730.DHAKA).date() == DEC_2  # the ledger keeps both


def test_with_november_submitted_it_counts_in_december_with_the_remark(org, w):
    with at(DEC_2):
        submitted(w, 2026, 11)
        received(w, NOV_29)
        november, december = row(w, 2026, 11), row(w, 2026, 12)
    assert november.closing == D(100)
    assert december.opening == D(100) and december.received == D(10)
    assert "বিলম্বিত এন্ট্রি, ২৯ নভেম্বর ২০২৬" in december.receipts[0].remark
    move = InventoryMovement.objects.select_related("txn").get(qty_delta=10)
    assert move.txn.real_date == NOV_29 and move.counts_on == DEC_2


def test_submitted_while_the_paper_waited(org, w):
    with at(DEC_2):
        doc = make(w, header={"received_on": NOV_29.isoformat()})
        go(w, doc["id"], "submit")
        w.approve(doc["id"], w.incharge)
        submitted(w, 2026, 11)
        w.approve(doc["id"], w.aen)
        assert row(w, 2026, 11).closing == D(100) and row(w, 2026, 12).received == D(10)


def test_an_open_month_before_a_submitted_one_is_left_alone_too(org, w):
    """October was never sent, November was: a late entry of October would change the opening of November."""
    with at(DEC_2):
        submitted(w, 2026, 11)
        assert services_dates.counting_day(w.store.office, date(2026, 10, 30)) == DEC_2
        assert services_dates.counting_day(w.store.office, date(2026, 12, 1)) == date(2026, 12, 1)
        submitted(w, 2026, 12)
        with pytest.raises(ValidationFailed):  # nowhere left to go
            services_dates.counting_day(w.store.office, NOV_29)
    assert lock.locked_months(w.store.office) == {(2026, 11), (2026, 12)}


# ---------------------------------------------------------------- no day below zero
def test_a_late_issue_an_earlier_day_cannot_bear_is_refused_with_the_day(org, w):
    with at(date(2026, 11, 25)):
        assert w.finish(ready(w, given(w, date(2026, 11, 25), 90))).status_code == 200  # 10 left
    with at(date(2026, 11, 28)):
        w.stock(500)  # 510 since the 28th
    with at(DEC_2):
        pk = given(w, date(2026, 11, 22), 30)
        res = w.go(pk, "submit")
        assert res.status_code == 422 and why(res) == "negative_on_day"
        error = res.json()["error"]
        assert "25/11/2026" in error["message"] and "২৫/১১/২০২৬" in error["message_bn"]
        assert w.finish(ready(w, given(w, date(2026, 11, 28), 30))).status_code == 200  # that day it was there


def test_the_same_is_checked_when_the_stock_leaves(org, w):
    """Two late papers of one day: each fits, both do not."""
    with at(DEC_2):
        w.stock(500)
        first, second = (ready(w, given(w, date(2026, 11, 22), 60)) for _ in range(2))
        assert w.finish(first).status_code == 200
        res = w.finish(second)
        assert res.status_code == 422 and why(res) == "negative_on_day"
        assert w.get(second)["stage"] == "READY"


def ready(w, pk):
    assert w.go(pk, "submit").json()["stage"] == "READY"
    return pk


def test_the_balance_of_any_day_comes_from_one_function(org, w):
    office, item = w.store.office, w.store.item.pk
    with at(date(2026, 11, 25)):
        w.finish(ready(w, given(w, date(2026, 11, 24), 40)))
    ledger = inventory.store_ledger([office.warehouse_id])
    held = {d: sum(inventory.balances_on(ledger, date(2026, 11, d)).values(), D(0)) for d in (19, 20, 23, 24, 30)}
    assert held == {19: 0, 20: 100, 23: 100, 24: 60, 30: 60}
    (key,) = inventory.balances_on(ledger, date(2026, 11, 30))
    assert key[1] == item
    assert inventory.lowest_since(key, date(2026, 11, 20)) == (date(2026, 11, 24), D(60))
    assert inventory.lowest_since(key, date(2026, 11, 1)) == (date(2026, 11, 1), D(0))


def test_a_date_to_come_is_refused_by_the_posting_itself(org, w):
    tomorrow = timezone.localdate() + timedelta(days=1)
    with pytest.raises(ValidationFailed):
        posting.check_days(org, tomorrow, {})
    key = next(iter(inventory.balances_on(inventory.store_ledger([w.store.office.warehouse_id]), DEC_2)))
    with pytest.raises(UnprocessableError):
        posting.check_days(org, NOV_29, {key: D(101)})
    posting.check_days(org, NOV_29, {key: D(100)})


# ---------------------------------------------------------------- the reason of a late entry
@pytest.mark.setting("br.entry.late_reason_days")
def test_a_late_entry_needs_a_reason(org, w):
    today = timezone.localdate()

    def goods(days, **more):
        header = {"received_on": (today - timedelta(days=days)).isoformat(), "late_reason": "", **more}
        return send(w.sk, "post", IN, body(w, header=header))

    def out(days, **more):
        return send(w.sk, "post", OUT, {**w.body(1), "real_date": (today - timedelta(days=days)).isoformat(), **more})

    assert goods(3).status_code == 201 and out(3).status_code == 201
    for res in (goods(4), out(4)):
        assert res.status_code == 400 and why(res) == "late_reason_required"
    assert goods(4, **REASON).json()["late_reason"] == REASON["late_reason"]
    kept = out(4, **REASON).json()
    assert kept["late_reason"] == REASON["late_reason"]
    older = {"real_date": (today - timedelta(days=9)).isoformat()}
    assert send(w.sk, "patch", f"{OUT}{kept['id']}/", older).status_code == 200  # the reason stays with it
    assert why(send(w.sk, "patch", f"{OUT}{kept['id']}/", {"late_reason": " "})) == "late_reason_required"
    w.set("br.entry.late_reason_days", 10)
    assert goods(4).status_code == 201 and out(4).status_code == 201
    w.set("br.entry.late_reason_days", 0)
    assert why(goods(1)) == "late_reason_required" and goods(0).status_code == 201


def test_a_date_to_come_is_refused(org, w):
    ahead = {"received_on": (timezone.localdate() + timedelta(days=1)).isoformat()}
    assert why(send(w.sk, "post", IN, body(w, header=ahead))) == "future_date"


# ---------------------------------------------------------------- limits and the month
def test_the_monthly_limit_counts_the_real_date(org, w):
    with at(DEC_2):
        w.finish(ready(w, given(w, NOV_29, 5)))
        man = Employee.objects.get(pk=w.man.pk)
        november = selectors_limits.drawn(org, w.store.office, man, NOV_29)
        assert [x.qty for x in november if x.pool] == [D(5)]
        assert [x for x in selectors_limits.drawn(org, w.store.office, man, DEC_2) if x.qty] == []


def test_a_late_issue_uses_the_limit_of_its_own_month(org, w):
    """8 a month: 5 of November and 5 of December are both within it; one more late 5 of November is above it."""
    with at(DEC_2):
        w.limit(None, 8)
        check = {
            "office": w.store.office.key, "person": str(w.man.pk),
            "lines": [{"item": str(w.store.item.pk), "pool": "IMP", "qty": "5"}],
        }  # fmt: skip
        ready(w, given(w, DEC_2, 5))
        ready(w, given(w, NOV_29, 5))  # ready, not handed out: it counts already, in November

        def used(**day):
            (row,) = send(w.sk, "post", "/limits/check/", {**check, **day}).json()
            return D(str(row["used"])), row["over"]

        assert used() == (D(5), True) and used(day="2026-11-30") == (D(5), True)
        assert used(day="2026-10-30") == (D(0), False)
        third = given(w, NOV_29, 5)
        assert w.go(third, "submit").json()["stage"] == "WAITING_TIER"


# ---------------------------------------------------------------- waiting stock, papers, rate
def test_stock_that_waits_for_approval_cannot_be_issued(org, w):
    doc = make(w, qty="1000")
    go(w, doc["id"], "submit")
    assert on_hand(w) == D(100)
    res = send(w.sk, "post", OUT, w.body(101))
    assert res.status_code == 400 and res.json()["error"]["message"] == "Not enough stock."


@pytest.mark.parametrize("kind", ["AGAINST_PR", "PROJECT", "CONTRACT", "SECTION_REHAB", "DIRECT", "RECOVERED"])
def test_each_kind_asks_for_a_paper_except_recovered_material(org, w, kind, monkeypatch):
    from apps.br_store import hooks
    from apps.br_store.tests.test_stock_in import _issue_expecting

    monkeypatch.setattr(hooks, "_receipt_checks", [])
    header = {"source": {"title_bn": "উৎস"}, "pr_ref": "PR-1"}
    if kind == "RECOVERED":
        header["issue"] = _issue_expecting(w)
    pool, grade = ("SAR", "SH") if kind not in ("AGAINST_PR", "DIRECT") else ("IMP", "NEW")
    doc = make(w, paper=False, kind=kind, pool=pool, grade=grade, header=header)
    res = go(w, doc["id"], "submit")
    if kind == "RECOVERED":
        assert res.status_code == 200, res.json()
    else:
        assert res.status_code == 400 and why(res) == "papers_required"
    # the rate: needed for what was bought, optional for what came from a project or was recovered
    bare = send(w.sk, "post", IN, body(w, kind=kind, pool=pool, grade=grade, header=header, rate=""))
    assert (bare.status_code == 400) is (kind in ("AGAINST_PR", "CONTRACT", "DIRECT")), bare.json()


# ---------------------------------------------------------------- CO-231: the approval per store and kind
@pytest.mark.setting("br.approval.in_*", "br.approval.direct_in")
@pytest.mark.parametrize(
    ("kind", "key"),
    [
        ("AGAINST_PR", "in_against_pr"), ("PROJECT", "in_project"), ("CONTRACT", "in_contract"),
        ("SECTION_REHAB", "in_section_rehab"), ("RECOVERED", "in_recovered"), ("DIRECT", "direct_in"),
    ],
)  # fmt: skip
def test_the_approval_of_the_aen_follows_the_switch_of_the_kind(org, w, kind, key):
    from apps.br_store import rulebook
    from apps.br_store.services_in import txn_of

    office = w.store.office

    def asked(**about):
        return [s.resolver for s in rulebook.steps("stock_in", office, switch=txn_of(kind), **about)]

    assert txn_of(kind) == key and asked() == ["office_in_charge", "sub_division"]
    w.set(f"br.approval.{key}", False)
    assert asked() == ["office_in_charge"]
    assert asked(by_incharge=True) == ["sub_division"]  # nobody approves their own entry
    w.set(f"br.enforce.incharge_{key}", False)
    assert asked() == []
    w.set(f"br.approval.{key}", True)
    assert asked() == ["sub_division"]


def test_with_both_approvals_off_a_receipt_is_stock_at_once(org, w):
    w.set("br.approval.direct_in", False)
    checked = make(w)
    assert go(w, checked["id"], "submit").json()["stage"] == "WAITING_INCHARGE"
    w.approve(checked["id"], w.incharge)
    assert on_hand(w) == D(110)  # the SSAE was the last one
    w.set("br.enforce.incharge_direct_in", False)
    assert go(w, make(w)["id"], "submit").json()["stage"] == "POSTED" and on_hand(w) == D(120)


def test_other_people_cannot_enter_a_late_paper(org, w):
    late = body(w, header={"received_on": NOV_29.isoformat()})
    assert send(client_for(holder(org, "SK-LKM"), org), "post", IN, late).status_code in (403, 404)
    assert send(client_for(w.aen, org), "post", IN, late).status_code == 403


def test_the_nightly_job_makes_the_old_figures_again(org, w):
    from apps.br_dash import services as dash
    from apps.br_dash.models import DailySnapshot

    office = w.store.office
    for day in (NOV_29, date(2026, 11, 30), date(2026, 12, 1)):
        dash.snapshot_office(office, day)
    with at(DEC_2):
        received(w, NOV_29)
    with at(date(2026, 12, 3), 1):
        dash.snapshot_all()
    rows = {r.day: r for r in DailySnapshot.objects.filter(office=office)}
    assert rows[NOV_29].receipts_qty == D(10) and rows[date(2026, 11, 30)].value > 0
    assert rows[NOV_29].value == rows[date(2026, 12, 1)].value == rows[DEC_2].value
