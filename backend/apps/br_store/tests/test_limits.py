# ruff: noqa: E501
"""13.2: limits per post and person. Which limit counts, what the month has used, what happens to a requisition above
it, and the Admin's side: add, change, copy, Excel out and in, and the rows of the first build that were moved over."""

from __future__ import annotations

import io
from datetime import date, datetime, timedelta
from decimal import Decimal as D
from importlib import import_module
from typing import Any
from uuid import uuid4

import pytest
from django.apps import apps as django_apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from openpyxl import Workbook, load_workbook

from apps.br_items.tests.world import build_store
from apps.br_org.models import Designation, Employee, Office
from apps.br_org.tests.test_api import as_, error_code, send
from apps.br_store import selectors_limits, services_limits
from apps.br_store.models import IssueLimit, PostLimit
from apps.br_store.services_limits import Ask, check_lines
from apps.br_store.tests.test_direct_out import CML, World
from apps.br_store.tests.test_requisitions import body, make, sent, step, w  # noqa: F401
from apps.br_store.tests.test_reversal import reverse
from apps.workflow.models import ApprovalInstance, InstanceStatus
from core.audit.models import AuditLog
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db

LKM = "SSAE/WAY-LKM"
L = "/store-settings/limits/"
NEW = {"line_no": 1, "grade": "NEW"}


@pytest.fixture
def world(org):
    made = World(org, build_store(org))
    made.stock(5000)
    made.incharge_off()
    return made


def person(world, post, mobile, office=None):
    return Employee.objects.create(
        organization=world.org, name_bn="করিম", name_en=f"Karim {post}", office=office or world.store.office,
        gang=None if office else world.gang, mobile=mobile, staff_type=post, email=f"{mobile}@example.test",
        designation=Designation.objects.get(organization=world.org, code=post if post != "OTHER" else "OPERATOR"),
    )  # fmt: skip


def asker(world):
    """The person who asks on the phone (`world.rc`), a mate."""
    made = person(world, "MATE", "01711000010")
    Employee.objects.filter(pk=made.pk).update(user=world.req)
    made.refresh_from_db()
    return made


def check(world, who, *asks, pool="IMP", **more):
    """The check of quantities of the item (or of (item, quantity) pairs) from Imprest."""
    lines = [a if isinstance(a, tuple) else (world.store.item, a) for a in asks]
    code = world.store.pool(pool).pk if pool else None
    return check_lines(world.store.office, who, [Ask(i.pk, D(q), code) for i, q in lines], **more)


def issue(world, who, qty, **kw):
    """A direct stock out to `who`, handed over."""
    given = world.body(qty, **kw)
    given["receiver"] = {"kind": "EMPLOYEE", "employee": str(who.pk)} if who else {"kind": "OFFICE_USE"}
    pk = send(world.sk, "post", "/direct-out/", given).json()["id"]
    assert world.go(pk, "submit").json()["stage"] == "READY"
    return pk


# ---------------------------------------------------------------- which limit counts
def test_the_example_of_the_workflow(world):
    """docs/WORKFLOW.md: Elastic Rail Clip, mate 200 per issue and 800 per month, keyman 50 and 150."""
    world.limit(200, 800, post="MATE")
    world.limit(50, 150, post="KEYMAN")
    mate, keyman = person(world, "MATE", "01711000011"), person(world, "KEYMAN", "01711000012")
    assert [check(world, mate, q)[0].over for q in (200, 201)] == [False, True]
    assert [check(world, keyman, q)[0].over for q in (50, 51, 200)] == [False, True, True]
    for _ in range(3):
        world.finish(issue(world, keyman, 50))
    (full,) = check(world, keyman, 1)
    assert (full.used, full.left, full.why) == (150, 0, ("month",))
    for _ in range(4):
        world.finish(issue(world, mate, 200))
    (full,) = check(world, mate, 201)
    assert (full.used, full.left, full.why) == (800, 0, ("issue", "month"))
    assert check(world, world.man, 5000)[0].rule is None  # an operator has no limit: the SSAE decides alone


def test_the_first_limit_found_is_used(world):
    """The person, then post and item, then post and category; each time the store's own value before the general."""
    mate, pool = person(world, "MATE", "01711000011"), world.store.pool("IMP").pk
    steps: list[dict[str, Any]] = [
        {"pool": pool, "post": "MATE", "office": None},
        {"pool": pool, "post": "MATE"},
        {"post": "MATE", "office": None},
        {"post": "MATE"},
        {"pool": pool, "employee": mate.pk, "office": None},
        {"pool": pool, "employee": mate.pk},
        {"employee": mate.pk, "office": None},
        {"employee": mate.pk},
    ]
    for number, step_ in enumerate(steps, start=1):  # each one is stronger than all before it
        row = world.limit(number, **step_)
        assert check(world, mate, 1)[0].rule == row, step_
    assert check(world, person(world, "MATE", "01711000019"), 1)[0].left == 4  # another mate: not that person's own
    assert check(world, person(world, "WAYMAN", "01711000013"), 1)[0].rule is None
    for row in PostLimit.objects.all():
        services_limits.remove_limit(world.admin, world.org, row.pk)
    assert check(world, mate, 10**6)[0].rule is None  # a removed limit no longer applies


def test_a_limit_of_one_store_is_not_for_another(world):
    world.limit(10, post="OTHER")
    lkm = Office.objects.get(organization=world.org, key=LKM)
    assert check_lines(lkm, world.man, [Ask(world.store.item.pk, D(11))])[0].rule is None


def test_a_limit_of_nothing_allows_nothing(world):
    world.limit(0)
    assert check(world, world.man, 1)[0].why == ("issue",) and not check(world, world.man, 0)[0].over
    assert check(world, world.man, 1)[0].times > 1000  # as large an excess as there is


def test_lines_under_one_limit_are_added_up_and_an_item_of_its_own_is_not(world):
    other, own = build_store(world.org, name="Other item").item, build_store(world.org, name="Own item").item
    world.limit(100, pool=world.store.pool("IMP").pk)
    world.limit(30, item=own)
    first, second, third = check(world, world.man, 60, (other, 60), (own, 30))
    assert first.over and second.over and first.asked == 120 and not third.over
    assert [c.over for c in check(world, world.man, 60, (own, 31))] == [False, True]
    assert not any(c.over for c in check(world, world.man, 60, (other, 40), pool="PET"))  # another category


def test_a_requisition_names_no_category_and_the_strictest_one_counts(world):
    world.limit(100, pool=world.store.pool("IMP").pk)
    world.limit(40, pool=world.store.pool("PET").pk, office=None)
    assert check(world, world.man, 41, pool=None)[0].over
    assert not check(world, world.man, 41, pool="IMP")[0].over


# ---------------------------------------------------------------- what the month has used
def test_both_routes_add_to_one_figure_and_unused_material_is_given_back(org, w):  # noqa: F811
    w.incharge_off()
    mate = asker(w)
    w.limit(200, 800, post="MATE")
    pk = make(w, qty="150")["id"]
    step(w.rc, pk, "submit")
    assert check(w, mate, 1)[0].used == 0  # nobody has agreed yet
    assert step(w.ic, pk, "approve").json()["state"] == "APPROVED"
    assert check(w, mate, 1)[0].used == 150  # approved and not collected
    assert step(w.sk, pk, "issue", quantities={"1": "100"}).status_code == 200
    assert check(w, mate, 1)[0].used == 150  # 100 handed over, 50 still to come
    out = issue(w, mate, 200)
    assert check(w, mate, 1)[0].used == 350  # approved, the code not yet given
    w.finish(out)
    assert check(w, mate, 1)[0].used == 350
    item = str(w.store.item.pk)
    assert (
        send(w.sk, "post", f"/direct-out/{out}/return/", {"item": item, "qty": "20", "grade": "NEW"}).status_code == 201
    )
    assert step(w.sk, pk, "return", line_no=1, qty="5", grade="NEW").status_code == 201
    assert check(w, mate, 1)[0].used == 325
    assert check(w, person(w, "MATE", "01711000011"), 1)[0].used == 0  # each person has their own month
    assert check(w, None, 1)[0].used == 0


def test_the_month_is_the_calendar_month_in_dhaka(world):
    world.limit(500, 500)
    pk = issue(world, world.man, 300)
    world.finish(pk)
    # 31 January 23:59 in Dhaka is still 31 January 17:59 UTC, one minute later February has begun
    last = timezone.make_aware(datetime(2026, 1, 31, 23, 59))
    assert timezone.get_current_timezone_name() == "Asia/Dhaka"
    assert selectors_limits.month_of(last)[0] == timezone.make_aware(datetime(2026, 1, 1))
    assert (
        selectors_limits.month_of(last)[1] == timezone.make_aware(datetime(2026, 2, 1)) == last + timedelta(minutes=1)
    )
    assert selectors_limits.month_of(date(2026, 12, 5))[1] == timezone.make_aware(datetime(2027, 1, 1))
    assert check(world, world.man, 1)[0].used == 300
    now = timezone.localdate()
    before = now.replace(day=1) - timedelta(days=1)
    assert check(world, world.man, 1, at=before)[0].used == 0  # another month
    issue(world, world.man, 100)  # ready, not collected: it leaves in the running month
    assert check(world, world.man, 1)[0].used == 400
    assert check(world, world.man, 1, at=before)[0].used == 0


def test_a_reversed_paper_and_a_waiting_one_count_for_nothing(world):
    world.limit(200, 300)
    pk = issue(world, world.man, 200)
    world.finish(pk)
    over = world.create(250)["id"]
    assert world.go(over, "submit").json()["stage"] == "WAITING_TIER"
    assert check(world, world.man, 1)[0].used == 200
    world.approve(over, world.aen)
    assert check(world, world.man, 1)[0].used == 450  # agreed by the AEN: on its way out
    assert check(world, world.man, 1, but=over)[0].used == 200
    reverse(world, "direct_out", pk)
    assert check(world, world.man, 1, but=over)[0].used == 0


def test_what_a_store_uses_itself_has_the_limit_of_other(world):
    world.limit(100, 150)
    world.finish(issue(world, None, 100))
    assert check(world, None, 60)[0].why == ("month",)
    assert check(world, world.man, 60)[0].used == 0  # a person of the same post is not the store


def test_a_limit_for_every_store_counts_what_was_drawn_in_every_store(world):
    world.limit(500, 500, office=None)
    world.finish(issue(world, world.man, 300))
    lkm = Office.objects.get(organization=world.org, key=LKM)
    (line,) = check_lines(lkm, world.man, [Ask(world.store.item.pk, D(201))])
    assert (line.used, line.why) == (300, ("month",))
    own = world.limit(500, 500, office=lkm)  # a store's own limit counts its own
    (line,) = check_lines(lkm, world.man, [Ask(world.store.item.pk, D(201))])
    assert (line.rule, line.used, line.over) == (own, 0, False)


# ---------------------------------------------------------------- BUG-201: requisitions
@pytest.fixture
def mate(w):  # noqa: F811
    asker(w)
    w.limit(20, 30, post="MATE")
    return w


def state(pk):
    from apps.workflow.models import Requisition

    return Requisition.objects.get(pk=pk).state


def test_a_requisition_above_the_limit_of_one_issue_also_needs_the_aen(org, mate):
    pk = sent(mate, "21")
    seen = step(mate.ic, pk, "approve").json()
    assert seen["state"] == "PENDING_APPROVAL"  # the SSAE agreed, the AEN decides
    assert seen["timeline"][-1]["action"] == "passed_on"
    aen = client_for(mate.aen, org)
    row = next(x for x in send(aen, "get", "/approvals/inbox/").json()["results"] if x["document_id"] == pk)
    about = send(aen, "get", f"/approvals/{row['id']}/").json()
    limit = next(f for f in about["facts"] if f["key"] == "limit")
    assert (
        "20 per issue, 30 per month, 0 drawn this month" in limit["value_en"] and "এ মাসে নেওয়া ০" in limit["value_bn"]
    )
    assert step(mate.ic, pk, "approve").status_code in (403, 409)  # not a second time
    assert step(aen, pk, "approve").json()["state"] == "APPROVED"
    steps = ApprovalInstance.objects.get(document_id=pk).steps
    assert [s["resolver"] for s in steps] == ["office_in_charge", "sub_division"]


def test_a_requisition_above_the_limit_of_the_month_also_needs_the_aen(org, mate):
    first = sent(mate, "20")
    assert step(mate.ic, first, "approve").json()["state"] == "APPROVED"
    second = sent(mate, "11")  # 20 + 11 is above 30
    assert step(mate.ic, second, "approve").json()["state"] == "PENDING_APPROVAL"
    assert step(client_for(mate.aen, org), second, "reject", comment="enough for this month").status_code == 200
    assert state(second) == "REJECTED"
    assert step(mate.ic, sent(mate, "10"), "approve").json()["state"] == "APPROVED"  # exactly 30


def test_direct_stock_out_uses_the_same_month(org, mate):
    mate.incharge_off()
    mate.finish(issue(mate, Employee.objects.get(user=mate.req), 20))
    assert step(mate.ic, sent(mate, "11"), "approve").json()["state"] == "PENDING_APPROVAL"


def test_the_ssae_cuts_the_quantity_down_to_the_limit_and_nobody_else_is_asked(org, mate):
    pk = sent(mate, "50")
    line = step(mate.ic, pk, "approve", quantities={"1": "20"}).json()
    assert line["state"] == "APPROVED" and D(str(line["lines"][0]["approved"])) == 20


def test_the_aen_may_approve_less_and_the_requester_may_get_it_back(org, mate):
    aen, pk = client_for(mate.aen, org), sent(mate, "50")
    step(mate.ic, pk, "approve", quantities={"1": "40"})
    assert send(aen, "get", f"/approvals/{ApprovalInstance.objects.get(document_id=pk).pk}/").json()["lines"][0]["qty"] in (
        40, "40.000", "40.000000",
    )  # what the SSAE agreed to, not what was asked  # fmt: skip
    assert step(aen, pk, "send-back", comment="how many are needed?").status_code == 200
    assert state(pk) == "DRAFT"
    assert step(mate.rc, pk, "submit").status_code == 200
    step(mate.ic, pk, "approve")
    assert step(aen, pk, "approve", quantities={"1": "35"}).json()["state"] == "APPROVED"


def test_what_the_ssae_wrote_goes_to_the_aen_once(org, mate):
    """The AEN answers it already, instead of the SSAE; the limit asks nobody else."""
    who = Employee.objects.get(user=mate.req)
    pk = make(mate, client=mate.ic, qty="25", via="OFFICE", requester=str(who.pk))["id"]
    step(mate.ic, pk, "submit")
    assert step(client_for(mate.aen, org), pk, "approve").json()["state"] == "APPROVED"


def test_an_aen_who_answers_for_the_ssae_has_answered_for_the_limit(org, mate):
    pk = sent(mate, "25")
    assert step(mate.ic, pk, "forward", to=str(mate.aen.pk), comment="above the limit").status_code == 200
    assert step(client_for(mate.aen, org), pk, "approve").json()["state"] == "APPROVED"


@pytest.mark.setting("br.approval.den_large_excess", "br.approval.large_excess_times")
def test_a_large_excess_on_a_requisition_goes_to_the_den_too(org, mate):
    mate.set("br.approval.den_large_excess", True)
    aen, den = client_for(mate.aen, org), client_for(mate.den, org)
    mate.limit(20, employee=Employee.objects.get(user=mate.req).pk)  # their own limit, without a month
    small, large = sent(mate, "60"), sent(mate, "70")  # three times 20 is no large excess, 70 is
    for pk in (small, large):
        step(mate.ic, pk, "approve")
    assert step(aen, large, "approve").json()["state"] == "PENDING_APPROVAL"
    assert step(den, large, "approve").json()["state"] == "APPROVED"
    assert step(aen, small, "approve").json()["state"] == "APPROVED"
    cut, kept = sent(mate, "300"), sent(mate, "300")
    for pk in (cut, kept):
        step(mate.ic, pk, "approve")
    assert step(aen, cut, "approve", quantities={"1": "50"}).json()["state"] == "APPROVED"  # no large excess any more
    mate.set("br.approval.den_large_excess", False)
    assert step(aen, kept, "approve").json()["state"] == "PENDING_APPROVAL"  # it keeps the rule it was sent with
    after = sent(mate, "300")
    step(mate.ic, after, "approve")
    assert step(aen, after, "approve").json()["state"] == "APPROVED"


def test_nobody_to_ask_is_said_and_nothing_is_approved(org, mate):
    from apps.br_org import holders

    pk = sent(mate, "25")
    offices = holders.chain(mate.store.office)
    asked = {x for office in offices for x in holders.holder_ids(office, ("AEN", "SAEN"))}
    assert mate.aen.pk in asked
    type(mate.aen).objects.filter(pk__in=asked).update(is_active=False)
    refused = step(mate.ic, pk, "approve")
    assert refused.status_code == 422 and error_code(refused) == "no_approver"
    assert state(pk) == "PENDING_APPROVAL"


def test_the_detail_says_where_the_person_stands(org, mate):
    pk = sent(mate, "25")
    line = send(mate.rc, "get", f"/requisitions/{pk}/").json()["lines"][0]["limit"]
    assert line["over"] and line["why"] == ["issue"] and D(str(line["left"])) == 20
    assert line["rule"]["by"] == "post" and line["rule"]["post"] == "MATE" and not line["rule"]["every_store"]
    step(mate.ic, pk, "approve", quantities={"1": "20"})
    assert send(mate.rc, "get", f"/requisitions/{pk}/").json()["lines"][0]["limit"] is None  # decided


# ---------------------------------------------------------------- the check for the screens
def test_where_a_person_stands_before_the_paper_is_sent(org, mate):
    item, who = str(mate.store.item.pk), Employee.objects.get(user=mate.req)

    def ask(client, qty="25", office=CML, **more):
        return send(client, "post", "/limits/check/", {"office": office, "lines": [{"item": item, "qty": qty}], **more})

    (mine,) = ask(mate.rc).json()
    assert mine["over"] and D(str(mine["left"])) == 20 and D(str(mine["rule"]["per_month"])) == 30
    assert ask(mate.rc, person="me").json() == [mine] == ask(mate.rc, person=str(who.pk)).json()
    assert ask(mate.rc, person=str(mate.man.pk)).status_code == 403  # another person's figures
    assert ask(mate.sk, person=str(who.pk)).json() == [mine]  # the store asks for everybody
    assert ask(mate.sk, person=str(mate.man.pk)).json()[0]["rule"] is None
    assert ask(mate.sk).json()[0]["rule"] is None  # office use: the post OTHER has no limit here
    assert ask(mate.sk, person=str(uuid4())).status_code == 404 and ask(mate.sk, person="x").status_code == 404
    assert ask(mate.rc, office=LKM).status_code == 404 and ask(mate.sk, office=LKM).status_code == 404
    assert ask(client_for(mate.den, org)).status_code in (403, 404)  # neither asks for items nor works in a store
    for typing in ("", "abc", "-5", "1e40"):
        assert not ask(mate.rc, typing).json()[0]["over"]
    assert ask(mate.rc, "২৫").json()[0]["over"]
    wrong = {"office": CML, "lines": [{"item": str(uuid4()), "qty": "1"}]}
    assert send(mate.rc, "post", "/limits/check/", wrong).status_code == 404


# ---------------------------------------------------------------- the Admin's side
@pytest.fixture
def store(org):
    return build_store(org)


def test_limits_are_added_changed_listed_and_removed(org, admin, store):
    given = {"office": CML, "post": "MATE", "item": str(store.item.pk), "per_issue": "200", "per_month": "800"}
    made = send(admin, "post", L, given)
    assert made.status_code == 201, made.content
    row = made.json()
    assert (row["office"], row["post"], row["item_code"], row["per_issue"]) == (CML, "MATE", store.item.code, "200.000")
    assert [x["id"] for x in send(admin, "get", f"{L}?office={CML}").json()] == [row["id"]]
    assert send(admin, "get", L).json() == []  # no store named: only what holds for all
    general = send(admin, "post", L, {**given, "office": ""}).json()
    assert general["office"] == "" and [x["id"] for x in send(admin, "get", L).json()] == [general["id"]]
    changed = send(admin, "patch", f"{L}{row['id']}/", {"per_issue": "300", "post": "KEYMAN"}).json()
    assert (changed["per_issue"], changed["per_month"], changed["post"]) == ("300.000", "800.000", "MATE")
    entry = AuditLog.objects.filter(action="br_store.limit.saved").order_by("at").last()
    assert entry is not None
    assert (entry.changes["before"]["per_issue"], entry.changes["after"]["per_issue"]) == ("200.000", "300.000")
    assert send(admin, "patch", f"{L}{row['id']}/", {"per_issue": "", "per_month": ""}).status_code == 400
    assert send(admin, "delete", f"{L}{row['id']}/").status_code == 204
    assert send(admin, "delete", f"{L}{row['id']}/").status_code == 404
    assert send(admin, "patch", f"{L}{row['id']}/", {"per_issue": "1"}).status_code == 404
    assert PostLimit.objects.filter(is_active=False).count() == 1
    assert AuditLog.objects.filter(action="br_store.limit.removed").count() == 1
    assert send(admin, "post", L, given).status_code == 201  # a removed one may come again


def test_a_limit_is_checked_before_it_is_saved(org, admin, store):
    item, pool = str(store.item.pk), str(store.pool("IMP").pk)
    who = str(Employee.objects.filter(organization=org)[0].pk)
    good = {"office": CML, "post": "MATE", "item": item, "per_issue": "1"}
    for change in (
        {"post": ""}, {"employee": who}, {"post": "BOSS"}, {"item": None}, {"pool": pool}, {"per_issue": ""},
        {"per_issue": "-1"}, {"per_issue": "abc"}, {"per_issue": "1e30"}, {"per_month": "NaN"},
    ):  # fmt: skip
        assert send(admin, "post", L, {**good, **change}).status_code == 400, change
    for change in ({"item": str(uuid4())}, {"post": "", "employee": str(uuid4())}, {"office": "NO-SUCH"}):
        assert send(admin, "post", L, {**good, **change}).status_code == 404, change
    assert send(admin, "post", L, good).status_code == 201
    again = send(admin, "post", L, {**good, "per_issue": "2"})
    assert again.status_code == 400 and again.json()["error"]["details"][0]["code"] == "limit_exists"
    assert send(admin, "post", L, {**good, "post": "", "employee": who}).status_code == 201
    assert send(admin, "post", L, {**good, "item": None, "pool": pool}).status_code == 201


def test_limits_are_copied_to_other_stores_and_existing_ones_are_kept_unless_replaced(org, admin, store):
    item = str(store.item.pk)
    who = str(Employee.objects.filter(organization=org)[0].pk)
    first = send(admin, "post", L, {"office": CML, "post": "MATE", "item": item, "per_issue": "200"}).json()
    send(admin, "post", L, {"office": CML, "employee": who, "item": item, "per_issue": "7"})  # stays with the person
    copy = {"from_office": CML, "to_offices": [LKM, CML]}
    assert send(admin, "post", L + "copy/", copy).json() == {"created": 1, "replaced": 0, "skipped": 0}
    assert [x["per_issue"] for x in send(admin, "get", f"{L}?office={LKM}").json()] == ["200.000"]
    send(admin, "patch", f"{L}{first['id']}/", {"per_issue": "300"})
    assert send(admin, "post", L + "copy/", copy).json() == {"created": 0, "replaced": 0, "skipped": 1}
    assert send(admin, "post", L + "copy/", {**copy, "replace": True}).json()["replaced"] == 1
    assert [x["per_issue"] for x in send(admin, "get", f"{L}?office={LKM}").json()] == ["300.000"]
    assert send(admin, "post", L + "copy/", {**copy, "to_offices": ["NO-SUCH"]}).status_code == 404
    send(admin, "post", L, {"post": "WAYMAN", "item": item, "per_issue": "5"})
    assert send(admin, "post", L + "copy/", {"from_office": "", "to_offices": [LKM]}).json()["created"] == 1


# ---------------------------------------------------------------- Excel
HEAD = ["store", "post", "person_mobile", "item_code", "category", "per_issue", "per_month"]


def sheet(*rows, head=HEAD):
    book = Workbook()
    book.active.append(head)
    for row in rows:
        book.active.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def bring(client, content, check="0"):
    return client.post(
        f"/api/v1/br{L}excel/?check={check}", {"file": SimpleUploadedFile("limits.xlsx", content)}, format="multipart"
    )


def test_limits_go_out_to_excel_and_come_back_changed(org, admin, store):
    code, mobile = store.item.code, "01711000077"
    who = Employee.objects.filter(organization=org)[0]
    Employee.objects.filter(pk=who.pk).update(mobile=mobile)
    send(
        admin,
        "post",
        L,
        {"office": CML, "post": "MATE", "item": str(store.item.pk), "per_issue": "200", "per_month": "800"},
    )
    rows = [
        [CML, "MATE", "", code, "", 250, 800],  # changed
        ["", "কি-ম্যান", "", code, "", "৫০", "150"],  # for every store, in Bangla
        [CML, "", 1711000077, "", "IMP", None, 90],  # a person; Excel dropped the first 0
    ]
    looked = bring(admin, sheet(*rows), check="1")
    assert looked.status_code == 200, looked.content
    report = looked.json()
    assert (report["created"], report["changed"], report["errors"], report["saved"]) == (2, 1, [], False)
    assert [c["action"] for c in report["changes"]] == ["changed", "created", "created"]
    assert D(str(report["changes"][0]["was"]["per_issue"])) == 200
    assert PostLimit.objects.count() == 1  # only looked at
    assert bring(admin, sheet(*rows)).json()["saved"] is True
    assert {(r.post, r.employee_id, r.per_issue, r.per_month) for r in PostLimit.objects.all()} == {
        ("MATE", None, 250, 800), ("KEYMAN", None, 50, 150), ("", who.pk, None, 90),
    }  # fmt: skip
    out = admin.get(f"/api/v1/br{L}excel/")
    assert out.status_code == 200 and "limits.xlsx" in out["Content-Disposition"]
    table = list(load_workbook(io.BytesIO(out.content)).active.iter_rows(values_only=True))
    assert list(table[0][:7]) == HEAD and len(table) == 4 and table[1][0] in (None, "")
    again = bring(admin, out.content).json()
    assert (again["same"], again["created"], again["changed"]) == (3, 0, 0)


def test_one_wrong_row_stops_the_file_and_every_wrong_row_is_named(org, admin, store):
    code = store.item.code
    rows = [
        [CML, "MATE", "", code, "", 1, 1], ["NO-SUCH", "MATE", "", code, "", 1, 1], [CML, "", "", code, "", 1, 1],
        [CML, "BOSS", "", code, "", 1, 1], [CML, "", "01999999999", code, "", 1, 1], [CML, "MATE", "", "", "", 1, 1],
        [CML, "MATE", "", "NO-SUCH", "", 1, 1], [CML, "MATE", "", "", "NO-SUCH", 1, 1], [CML, "KEYMAN", "", code, "", "x", 1],
        [CML, "KEYMAN", "", code, "", 1, -1], [CML, "KEYMAN", "", code, "", None, None], [CML, "MATE", "", code, "", 2, 2],
    ]  # fmt: skip
    report = bring(admin, sheet(*rows)).json()
    assert [(e["row"], e["column"]) for e in report["errors"]] == [
        (3, "store"), (4, "post_or_person"), (5, "post"), (6, "person_mobile"), (7, "item_or_category"),
        (8, "item_code"), (9, "category"), (10, "per_issue"), (11, "per_month"), (12, "no_number"), (13, "twice"),
    ]  # fmt: skip
    assert not report["saved"] and PostLimit.objects.count() == 0
    assert bring(admin, b"not excel").status_code == 400
    assert bring(admin, sheet(head=["a", "b"])).status_code == 400
    assert admin.post(f"/api/v1/br{L}excel/", {}, format="multipart").status_code == 400
    assert bring(as_(org, "SK-CML"), sheet(*rows)).status_code == 403


# ---------------------------------------------------------------- the rows of the first build
def test_the_limits_of_the_first_build_become_limits_for_every_post(org, store):
    old: dict[str, Any] = {"organization": org, "created_by": store.actor}
    lkm = Office.objects.get(organization=org, key=LKM)
    IssueLimit.objects.create(
        **old, office=store.office, item=store.item, per_issue_qty=500, per_month_qty=4000, per_issue_value=9
    )
    IssueLimit.objects.create(**old, office=store.office, pool=store.pool("IMP"), per_month_value=100)  # only taka
    IssueLimit.objects.create(**old, office=lkm, item=store.item, per_issue_qty=1, is_active=False)  # removed before
    copy = import_module("apps.br_store.migrations.0017_limits_per_post").copy
    said: list[str] = []
    copy(django_apps, None, say=said.append)
    rows = PostLimit.objects.all()
    assert {(r.post, r.office_id, r.per_issue, r.per_month) for r in rows} == {
        (post, store.office.pk, 500, 4000) for post in ("MATE", "KEYMAN", "WAYMAN", "OTHER")
    }
    assert "1 moved as 4 limits per post; 2 had an amount in taka" in said[0]
    copy(django_apps, None, say=said.append)
    assert rows.count() == 4 and IssueLimit.objects.count() == 3  # again: nothing new, and the old rows stay


def test_a_paper_waits_for_the_people_the_limit_names(org, mate):
    pk = sent(mate, "25")
    step(mate.ic, pk, "approve")
    waiting = ApprovalInstance.objects.get(document_id=pk, status=InstanceStatus.PENDING)
    assert mate.aen.pk in waiting.waiting_on and mate.incharge.pk not in waiting.waiting_on
