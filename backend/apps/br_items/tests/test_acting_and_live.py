"""12.3 with a real approval: the opening stock of Cumilla waits for its In-Charge, who goes on leave; and a store goes
live after its checks."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.db import transaction
from django.utils import timezone

from apps.br_comms.notify import recipients
from apps.br_items.models import OpeningSession
from apps.br_org import golive, holders, services, services_acting
from apps.br_org.models import Designation, Employee, Office, OfficeStatus
from apps.br_org.tests.test_api import error_code, get, send
from apps.br_org.tests.test_scope import holder
from apps.inventory.models import InventoryBalance, InventoryTransaction
from apps.inventory.services.posting import reverse_transaction
from apps.workflow.models import ApprovalInstance
from core.common.exceptions import ConflictError, ValidationFailed
from core.organizations.tests.fixtures import client_for
from core.rbac.models import RoleAssignment
from core.settings_registry import services as settings_services

from .test_opening import line, put
from .world import build_store

pytestmark = pytest.mark.django_db
CML, URL = "SSAE/WAY-CML", "/opening/SSAE/WAY-CML/"


class World:
    def __init__(self, org):
        RoleAssignment.objects.filter(role__code__in=("SSAE-CML", "SK-CML", "AEN-CML")).update(is_active=False)
        self.org, self.store = org, build_store(org)
        self.office = Office.objects.get(key=CML)
        self.admin, self.ssae = holder(org, "BR-ADMIN"), holder(org, "SSAE-CML")
        self.keeper, self.aen, self.other = holder(org, "SK-CML"), holder(org, "AEN-CML"), holder(org, "SSAE-FNI")
        for n, (user, name) in enumerate(((self.ssae, "করিম"), (self.other, "সেলিম")), start=1):
            Employee.objects.create(
                organization=org, user=user, office=self.office, name_bn=name, name_en=user.username,
                mobile=f"0171190010{n}", staff_type="OFFICER",
                designation=Designation.objects.get(organization=org, code="SSAE/WAY"),
            )  # fmt: skip

    def submit(self):
        keeper = client_for(self.keeper, self.org)
        assert put(keeper, [line(self.store.item, 10)]).status_code == 200
        assert send(keeper, "post", URL + "submit/").status_code == 200
        return ApprovalInstance.objects.get(document_id=OpeningSession.objects.get(office=self.office).pk)

    def on_leave(self, start=0, end=3):
        today = timezone.localdate()
        return services_acting.name_acting(
            self.admin, self.office, "SSAE", self.other,
            starts_on=today + timedelta(days=start), ends_on=today + timedelta(days=end), reason="ছুটি",
        )  # fmt: skip

    def approve(self, user):
        return send(client_for(user, self.org), "post", URL + "approve/")


@pytest.fixture
def w(org):
    return World(org)


def test_an_approval_sent_during_leave_is_answered_by_the_acting_person_only(w):
    w.on_leave()
    waiting = w.submit()
    assert waiting.waiting_on == [w.other.pk]
    assert w.approve(w.ssae).status_code == 403
    assert w.approve(w.other).status_code == 200
    waiting.refresh_from_db()
    assert waiting.current_step == 1


def test_an_approval_sent_before_the_leave_moves_to_the_acting_person_and_back(w):
    waiting = w.submit()
    assert waiting.waiting_on == [w.ssae.pk]
    acting = w.on_leave()
    waiting.refresh_from_db()
    assert waiting.waiting_on == [w.other.pk]
    assert w.approve(w.ssae).status_code == 403
    services_acting.end_acting(w.admin, w.org, acting.pk)
    waiting.refresh_from_db()
    assert waiting.waiting_on == [w.ssae.pk]
    assert w.approve(w.other).status_code in (403, 404)
    assert w.approve(w.ssae).status_code == 200


def test_the_nightly_job_moves_approvals_when_the_day_comes(w, monkeypatch):
    waiting = w.submit()
    w.on_leave(start=1, end=1)
    waiting.refresh_from_db()
    assert waiting.waiting_on == [w.ssae.pk]
    now = timezone.now()
    for days, person in ((1, w.other), (2, w.ssae)):
        monkeypatch.setattr(timezone, "now", lambda d=days: now + timedelta(days=d))
        assert services_acting.follow_the_day() == 1
        waiting.refresh_from_db()
        assert waiting.waiting_on == [person.pk]


def test_the_history_shows_for_whom_the_person_acted(w):
    w.on_leave()
    waiting = w.submit()
    assert w.approve(w.other).status_code == 200
    assert w.approve(w.aen).status_code == 200
    answer = client_for(w.admin, w.org).get(f"/api/v1/approvals/{waiting.pk}/")
    assert answer.status_code == 200, answer.content
    noted = {r["actor"]: r["acting_for"] for r in answer.json()["actions"]}
    assert noted[str(w.other.pk)]["name_bn"] == "করিম" and noted[str(w.other.pk)]["post"] == "SSAE"
    assert noted[str(w.aen.pk)] is None


def test_messages_go_to_the_acting_person(w):
    w.on_leave()
    for kind in ("OFFICE_POST:SSAE", "SCOPE_POST:SSAE"):
        people = recipients.resolve(kind, organization=w.org, office=w.office, actor=None, context={})
        assert w.other in people and w.ssae not in people, kind


# ---------------------------------------------------------------- going live
def prepare(office):
    Office.objects.filter(pk=office.pk).update(status=OfficeStatus.PREPARING, live_since=None)
    office.refresh_from_db()


def test_a_store_goes_live_only_when_every_check_says_yes(w):
    prepare(w.office)
    checks = {c["code"]: c["ok"] for c in golive.readiness(w.office)}
    assert checks == {"in_charge": True, "memo_number": True, "opening": False}
    with pytest.raises(ConflictError) as error:
        golive.go_live(w.office, actor=w.admin)
    assert error.value.code == "not_ready"
    w.submit()
    assert w.approve(w.ssae).status_code == 200
    assert w.approve(w.aen).status_code == 200  # the opening stock posts while the store is being prepared
    office = golive.go_live(w.office, actor=w.admin)
    assert office.status == OfficeStatus.LIVE and office.live_since is not None


def test_a_store_without_an_in_charge_or_with_a_bad_number_is_not_ready(w):
    Employee.objects.filter(user=w.ssae).update(mobile="12345")
    assert {c["code"]: c["ok"] for c in golive.readiness(w.office)}["in_charge"] is False


def test_a_proposed_store_cannot_go_live_at_once(w):
    Office.objects.filter(pk=w.office.pk).update(status=OfficeStatus.PROPOSED)
    w.office.refresh_from_db()
    with pytest.raises(ConflictError) as error:
        golive.go_live(w.office, actor=w.admin)
    assert error.value.code == "not_preparing"


def test_an_open_store_name_check_uses_no_setting(w):
    settings_services.set_value(None, "br.store.name_format", "X {name}", organization=w.org, reason="x")
    w.office.refresh_from_db()
    prepare(w.office)
    with pytest.raises(ValidationFailed, match="X Cumilla is not live yet"):
        golive.on_posted(type("T", (), {"warehouse_id": w.office.warehouse_id, "txn_type": "ISSUE"})(), None, None)


@pytest.mark.parametrize("status", [OfficeStatus.PROPOSED, OfficeStatus.PREPARING, OfficeStatus.CLOSED])
def test_a_real_posting_of_a_store_that_is_not_live_is_refused_and_changes_nothing(w, status):
    received = w.store.post("RECEIPT", w.store.line(10))
    Office.objects.filter(pk=w.office.pk).update(status=status)
    before = list(InventoryBalance.objects.order_by("pk").values_list("pk", "on_hand"))
    count = InventoryTransaction.objects.count()
    for move in (
        lambda: w.store.post("RECEIPT", w.store.line(5)),
        lambda: w.store.post("ISSUE", w.store.line(5, issue=True)),
        lambda: reverse_transaction(received.transaction, actor=w.admin, reason="x"),
    ):
        with pytest.raises(ValidationFailed, match="is not live yet"), transaction.atomic():
            move()
    assert list(InventoryBalance.objects.order_by("pk").values_list("pk", "on_hand")) == before
    assert InventoryTransaction.objects.count() == count


def test_the_admin_turns_a_store_live_through_the_api_and_others_do_not(w):
    prepare(w.office)
    admin = client_for(w.admin, w.org)
    data = get(admin, f"/offices/{CML}/live/").json()
    assert data["status"] == "PREPARING" and {c["code"] for c in data["checks"]} == {
        "in_charge",
        "memo_number",
        "opening",
    }
    assert error_code(send(admin, "post", f"/offices/{CML}/live/")) == "not_ready"
    for user in (w.ssae, w.aen):
        assert send(client_for(user, w.org), "post", f"/offices/{CML}/live/").status_code == 403
    w.submit()
    assert w.approve(w.ssae).status_code == w.approve(w.aen).status_code == 200
    res = send(admin, "post", f"/offices/{CML}/live/")
    assert res.status_code == 200 and res.json()["status"] == "LIVE" and res.json()["live_since"]
    # an edit cannot do it the short way
    services.update_office(Office.objects.get(key=CML), phone="1")
    assert send(admin, "patch", f"/offices/{CML}/", {"status": "PROPOSED"}).status_code == 400


def test_a_paper_the_absent_in_charge_writes_still_waits_for_the_acting_person(w):
    """BUG-214: they counted as the In-Charge, so their own paper skipped the In-Charge step."""
    absent = client_for(w.ssae, w.org)
    w.on_leave()
    assert put(absent, [line(w.store.item, 10)]).status_code == 200
    assert send(absent, "post", URL + "submit/").status_code == 200
    waiting = ApprovalInstance.objects.get(document_id=OpeningSession.objects.get(office=w.office).pk)
    assert waiting.waiting_on == [w.other.pk]
    assert not holders.is_in_charge(w.ssae, w.org, w.office)
    assert holders.is_in_charge(w.other, w.org, w.office)
    assert not holders.is_in_charge(w.keeper, w.org, w.office)
