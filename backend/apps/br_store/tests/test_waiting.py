"""13.1, CO-229: a paper that waits reminds its approvers, and after some days the DEN may answer the AEN/SAEN step.
The job runs from Celery beat; twice at the same moment changes and sends nothing."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.conf import settings
from django.utils import timezone

from apps.br_comms.models import Delivery
from apps.br_items.tests.world import build_store
from apps.br_org import services_acting
from apps.br_org.models import Designation, Employee
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_store import tasks
from apps.br_store.services_waiting import remind_and_escalate
from apps.br_store.tests import test_move, test_stock_in
from apps.br_store.tests.test_direct_out import World
from apps.workflow.models import ApprovalInstance, InstanceStatus
from core.common.exceptions import ApiError
from core.organizations.tests.fixtures import client_for
from core.rbac.models import RoleAssignment

pytestmark = pytest.mark.django_db

REMINDER, DEN = "br.approval.reminder", "br.approval.den_may_act"


@pytest.fixture
def w(org):
    world = World(org, build_store(org))
    world.stock(1000)
    return world


@pytest.fixture
def as_ssae(org, w):
    """Names somebody to act for the Store In-Charge from today."""

    def name(person):
        if not Employee.objects.filter(user=person).exists():
            Employee.objects.create(
                organization=org,
                user=person,
                office=w.store.office,
                name_bn="ভারপ্রাপ্ত",
                name_en=person.username,
                designation=Designation.objects.get(organization=org, code="SSAE/WAY"),
                staff_type="OFFICER",
            )
        day = timezone.localdate()
        services_acting.name_acting(
            holder(org, "BR-ADMIN"),
            w.store.office,
            "SSAE",
            person,
            starts_on=day,
            ends_on=day + timedelta(days=9),
            reason="ছুটি",
        )

    return name


def at(days, hours=0):
    return timezone.now() + timedelta(days=days, hours=hours, minutes=1)


def told(code):
    return {d.recipient_id for d in Delivery.objects.filter(event_code=code, channel="IN_APP")}


def waiting(pk):
    return {str(x) for x in ApprovalInstance.objects.get(document_id=pk, status=InstanceStatus.PENDING).waiting_on}


@pytest.mark.setting("br.approval.reminder_days")
def test_the_approver_is_reminded_after_the_days_of_the_setting_and_again(org, w):
    pk = test_move.damage(w).json()["id"]
    assert remind_and_escalate(at(0, 23)) == {"reminded": 0, "den": 0}
    assert remind_and_escalate(at(1)) == {"reminded": 1, "den": 0}
    assert w.aen.pk in told(REMINDER) and w.den.pk not in told(REMINDER) and str(w.den.pk) not in waiting(pk)
    assert remind_and_escalate(at(1)) == {"reminded": 0, "den": 0}  # safe to run twice
    assert remind_and_escalate(at(2, 1))["reminded"] == 1


@pytest.mark.setting("br.approval.reminder_days")
def test_a_longer_reminder_time_waits_longer(org, w):
    w.set("br.approval.reminder_days", 2)
    test_move.damage(w)
    assert remind_and_escalate(at(1))["reminded"] == 0
    assert remind_and_escalate(at(2))["reminded"] == 1


@pytest.mark.setting("br.approval.den_after_days")
def test_after_three_days_the_den_may_answer_and_is_told_that_day(org, w):
    pk = test_move.damage(w).json()["id"]
    inbox = "/approvals/inbox/"
    den = client_for(w.den, org)
    remind_and_escalate(at(2, 23))
    assert send(den, "get", inbox).json()["results"] == []
    assert remind_and_escalate(at(3))["den"] == 1
    assert w.den.pk in told(DEN) and w.aen.pk not in told(DEN)
    assert {str(w.aen.pk), str(w.den.pk)} <= waiting(pk)
    assert remind_and_escalate(at(3)) == {"reminded": 0, "den": 0}
    assert Delivery.objects.filter(event_code=DEN, channel="IN_APP", recipient=w.den).count() == 1
    row = send(den, "get", inbox).json()["results"][0]
    assert send(den, "post", f"/approvals/{row['id']}/act/", {"action": "APPROVE"}).status_code == 200
    assert send(w.sk, "get", f"/damage/{pk}/").json()["stage"] == "WRITTEN_OFF"


@pytest.mark.setting("br.approval.den_after_days")
def test_the_days_of_a_paper_under_way_do_not_change(org, w):
    test_move.damage(w)
    w.set("br.approval.den_after_days", 5)
    assert remind_and_escalate(at(3))["den"] == 1  # sent when it was three
    test_move.move(w)
    assert remind_and_escalate(at(4))["den"] == 0
    assert remind_and_escalate(at(5))["den"] == 1


def test_the_aen_may_still_answer_after_the_den_was_let_in(org, w):
    pk = test_move.move(w).json()["id"]
    remind_and_escalate(at(3))
    w.approve(pk, w.aen)
    assert send(w.sk, "get", f"/pool-moves/{pk}/").json()["stage"] == "POSTED"


def test_the_days_of_the_second_step_begin_with_that_step(org, w):
    """A stock in: the SSAE's own step never goes to the DEN, and the AEN gets three days of their own."""
    pk = test_stock_in.make(w)["id"]
    test_stock_in.go(w, pk, "submit")
    assert remind_and_escalate(at(9)) == {"reminded": 1, "den": 0}
    assert w.incharge.pk in told(REMINDER) and w.aen.pk not in told(REMINDER)
    w.approve(pk, w.incharge)
    assert remind_and_escalate(at(2))["den"] == 0
    assert remind_and_escalate(at(3))["den"] == 1


def test_a_purchase_or_an_over_limit_issue_never_goes_past_the_aen(org, w):
    w.incharge_off()
    w.limit(per_issue=5)
    pk = w.create(6)["id"]
    w.go(pk, "submit")
    assert remind_and_escalate(at(10)) == {"reminded": 1, "den": 0}


def test_an_answered_paper_is_left_alone(org, w):
    pk = test_move.damage(w).json()["id"]
    w.approve(pk, w.aen)
    assert remind_and_escalate(at(10)) == {"reminded": 0, "den": 0}


def test_the_den_cannot_answer_a_paper_they_wrote_themselves(org, w, as_ssae):
    """The DEN acts for the SSAE and reports the damage: the days pass, the DEN is still not asked."""
    as_ssae(w.den)
    res = test_move.damage(w, client=client_for(w.den, org))
    assert res.status_code == 201, res.json()
    remind_and_escalate(at(4))
    assert str(w.aen.pk) in waiting(res.json()["id"]) and str(w.den.pk) not in waiting(res.json()["id"])
    assert w.den.pk not in told(DEN)
    with pytest.raises(ApiError):
        w.approve(res.json()["id"], w.den)


def test_the_acting_ssae_cannot_answer_their_own_paper_as_aen(org, w, as_ssae):
    """The only AEN acts for the SSAE and writes the paper: nobody is left, so it is not sent and says why."""
    others = RoleAssignment.objects.filter(role__code__in=("AEN-CML", "SAEN-CML")).exclude(user=w.aen)
    others.update(is_active=False)  # the demo has people there too
    as_ssae(w.aen)
    client = client_for(w.aen, org)
    res = test_move.damage(w, client=client)
    assert res.status_code == 422 and res.json()["error"]["code"] == "no_approver"
    assert "AEN" in res.json()["error"]["message"]
    assert test_move.qty(w, "DAMAGED") == 0  # nothing is blocked by a paper that was not sent
    saen = holder(org, "SAEN-CML")
    res = test_move.damage(w, client=client)
    assert res.status_code == 201 and waiting(res.json()["id"]) == {str(saen.pk)}


def test_the_job_runs_every_hour_from_celery_beat():
    entry = settings.CELERY_BEAT_SCHEDULE["br-waiting-papers"]
    assert entry["task"] == tasks.remind_and_escalate.name
