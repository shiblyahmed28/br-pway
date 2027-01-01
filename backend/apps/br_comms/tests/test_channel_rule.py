"""14.5: who is told what, and how ("Messages" in docs/WORKFLOW.md), with the matrix a new install has."""

from __future__ import annotations

import importlib

import pytest
from django.apps import apps as django_apps

from apps.br_comms import devices, services
from apps.br_comms.adapters.push.base import PushResult
from apps.br_comms.adapters.push.mock import MockPushAdapter
from apps.br_comms.models import Delivery, DeliveryStatus, MatrixCell, PushDevice, SmsDay, SmsOutbox
from apps.br_comms.notify import catalogue, push_text
from apps.br_comms.notify import services as notify
from apps.br_comms.notify.services import emit
from apps.br_comms.otp import OtpService
from apps.br_comms.tests.helpers import set_setting
from apps.br_comms.tests.test_notify import boss, office, switch, user  # noqa: F401
from core.common.exceptions import ValidationFailed

pytestmark = pytest.mark.django_db
BELL, PUSH, SMS, EMAIL = "IN_APP", "PUSH", "SMS", "EMAIL"


@pytest.fixture
def told(org, django_capture_on_commit_callbacks):
    """Send an event and read who got it: {person: channels that really went}."""

    def run(code: str, *, key="SSAE/WAY-CML", actor=None, **context) -> dict[str, set[str]]:
        Delivery.objects.all().delete()
        people = {
            k: [str(user(x).pk) for x in v] if isinstance(v, list) else str(user(v).pk) for k, v in context.items()
        }
        if "other" in people:
            people["extra_office_ids"] = [str(office(org, "SSAE/WAY-LKM").pk)]
            del people["other"]
        with django_capture_on_commit_callbacks(execute=True):
            emit(code, office=office(org, key), actor=actor, context=people)
        found: dict[str, set[str]] = {}
        for row in Delivery.objects.filter(status=DeliveryStatus.SENT).select_related("recipient"):
            found.setdefault(row.recipient.username if row.recipient else row.address, set()).add(row.channel)
        return found

    return run


def phone(name: str) -> PushDevice:
    return devices.register(user(name), f"phone-of-{name}")


# ---------------------------------------------------------------- one test for each row of the table
WAITING = [
    "br.approval.next_step", "br.approval.reminder", "br.approval.den_may_act", "br.audit.submitted",
    "br.damage.submitted", "br.direct_out.approval_needed", "br.direct_out.submitted", "br.opening.submitted",
    "br.pr.submitted", "br.stock_in.submitted", "br.transfer.requested", "br.transfer.report_submitted",
]  # fmt: skip
TO_WRITER = [
    "br.paper.approved", "br.paper.sent_back", "br.paper.rejected", "br.direct_out.ready", "br.direct_out.sent_back",
    "br.direct_out.rejected", "br.stock_in.approved", "br.stock_in.sent_back", "br.stock_in.rejected",
]  # fmt: skip
TO_REQUESTER = ["br.req.approved", "br.req.sent_back", "br.req.rejected"]


@pytest.mark.parametrize("code", WAITING)
def test_something_waits_for_approval_the_approver(told, code):
    phone("aen.cml")
    assert told(code, approver_user_ids=["aen.cml", "saen.cml"]) == {"aen.cml": {BELL, PUSH}, "saen.cml": {BELL, SMS}}


@pytest.mark.parametrize(
    ("code", "who"), [*((c, "subject_user_id") for c in TO_WRITER), *((c, "requester_user_id") for c in TO_REQUESTER)]
)
def test_approved_sent_back_or_rejected_the_person_who_sent_it(told, code, who):
    assert told(code, **{who: "sk.cml"}) == {"sk.cml": {BELL, SMS}}
    phone("sk.cml")
    assert told(code, **{who: "sk.cml"}) == {"sk.cml": {BELL, PUSH}}


@pytest.mark.parametrize("code", ["br.req.ready", "br.req.issued", "br.direct_out.posted"])
def test_items_ready_or_issued_the_requester(told, code):
    assert told(code, requester_user_id="01730000228")["01730000228"] == {BELL, SMS}
    phone("01730000228")
    assert told(code, requester_user_id="01730000228")["01730000228"] == {BELL, PUSH}


@pytest.mark.parametrize("code", ["br.transfer.ordered", "br.transfer.dispatched", "br.transfer.received"])
def test_transfer_ordered_sent_or_received_both_stores_and_the_officer(told, code):
    phone("aen.cml")
    got = told(code, other="sk.cml", subject_user_id="aen.cml")
    stores = {"ssae.cml", "sk.cml", "ssae.lkm", "sk.lkm"}
    assert got == {"aen.cml": {BELL, PUSH}, **{name: {BELL, SMS} for name in stores}}


def test_stock_below_reorder_level_ssae_and_aen_saen(told):
    phone("ssae.cml")
    assert told("br.stock.below_reorder") == {
        "ssae.cml": {BELL, PUSH}, "aen.cml": {BELL, SMS}, "saen.cml": {BELL, SMS},
    }  # fmt: skip


def test_monthly_return_submitted_the_officers_by_email(told):
    phone("den1.ctg")
    got = told("br.return.submitted")
    assert got == {
        "aen.cml": {BELL, EMAIL}, "saen.cml": {BELL, EMAIL}, "den1.ctg": {BELL, PUSH, EMAIL},
        "ce.east": {BELL, EMAIL}, "adg.infra": {BELL, EMAIL},
    }  # fmt: skip


# ---------------------------------------------------------------- the channel rule
def test_only_the_return_and_files_go_by_email(org):
    on = MatrixCell.objects.filter(channel=EMAIL, enabled=True).values_list("event_code", flat=True)
    assert set(on) == {"br.return.submitted", "br.return.not_submitted", "br.report.scheduled", "br.user.created"}


def test_a_person_with_the_app_gets_no_sms_except_codes(told, org, boss):  # noqa: F811
    phone("aen.cml")
    for event in catalogue.all_events():  # even when the Admin switches SMS on for everything
        for kind in event.recipient_kinds:
            switch(boss, event.code, kind, SMS)
            switch(boss, event.code, kind, EMAIL, enabled=False)
    SmsOutbox.objects.all().delete()
    for event in catalogue.all_events():
        who = {"subject_user_id": "aen.cml", "requester_user_id": "aen.cml", "approver_user_ids": ["aen.cml"]}
        told(event.code, actor=user("aen.cml"), **who)
    number = services.international(services.normalise_mobile(mobile_of("aen.cml")) or "")
    assert not SmsOutbox.objects.filter(to=number).exists()
    set_setting(org, "br.otp.channel", "sms")
    OtpService().send("LOGIN", user=user("aen.cml"))
    assert SmsOutbox.objects.filter(to=number).count() == 1


def mobile_of(name: str) -> str:
    from apps.br_comms import otp

    return otp.contacts_of(user(name)).mobile


def test_the_log_says_why_there_was_no_sms(told):
    phone("sk.cml")
    told("br.stock_in.approved", subject_user_id="sk.cml")
    row = Delivery.objects.get(channel=SMS)
    assert (row.status, row.error) == (DeliveryStatus.SKIPPED, "has_app")


def test_when_the_app_is_gone_the_sms_goes_after_all(told, monkeypatch):
    phone("sk.cml")
    dead = PushResult("FAILED", "mock", error="UNREGISTERED", retry=False, dead=True)
    monkeypatch.setattr(MockPushAdapter, "send", lambda *a: dead)
    assert told("br.stock_in.approved", subject_user_id="sk.cml") == {"sk.cml": {BELL, SMS}}
    row = Delivery.objects.get(channel=PUSH)
    assert (row.status, row.error) == (DeliveryStatus.FAILED, "no_device") and not PushDevice.objects.exists()


def test_a_push_that_fails_for_a_while_is_tried_again(told, monkeypatch):
    phone("sk.cml")
    down = PushResult("FAILED", "mock", error="UNAVAILABLE", retry=True)
    monkeypatch.setattr(MockPushAdapter, "send", lambda *a: down)
    told("br.stock_in.approved", subject_user_id="sk.cml")
    row = Delivery.objects.get(channel=PUSH)
    while row.status == DeliveryStatus.PENDING:
        notify.attempt(row.pk)
        row.refresh_from_db()
    assert (row.status, row.attempts, row.error) == (DeliveryStatus.FAILED, notify.MAX_ATTEMPTS, "push_failed")
    assert Delivery.objects.get(channel=SMS).status == DeliveryStatus.SKIPPED  # the app is there, the bell has it


# ---------------------------------------------------------------- what a locked phone shows
def test_a_push_names_nobody_and_no_quantity(told, monkeypatch):
    shown: list[tuple[str, str, dict[str, str]]] = []

    def ring(self, token, title, body, data):
        shown.append((title, body, data))
        return PushResult("MOCKED", "mock")

    monkeypatch.setattr(MockPushAdapter, "send", ring)
    phone("aen.cml")
    told("br.stock_in.submitted", approver_user_ids=["aen.cml"])
    ((title, body, data),) = shown
    assert (title, body) in {("পি-ওয়ে এমএমএস", "একটি কাগজ আপনার উত্তরের অপেক্ষায় আছে।"),
                             ("P-Way MMS", "A paper is waiting for your answer.")}  # fmt: skip
    assert set(data) == {"link", "message"}


def test_every_push_text_is_free_of_values_and_known_codes_exist():
    assert all(catalogue.get_event(code) for code in push_text.known_codes())
    for event in catalogue.all_events():
        for lang in catalogue.LANGS:
            title, body = push_text.default_text(event.code, lang)
            assert title and body and not any(c.isdigit() or c in "{}%" for c in title + body)


def test_the_admin_writes_the_push_text_but_no_values(org, boss, told):  # noqa: F811
    own = {"event_code": "br.stock_in.approved", "channel": PUSH, "lang": "bn", "subject": "পি-ওয়ে"}
    for body in ("{{ qty }} টি", "{% if qty %}x{% endif %}"):
        with pytest.raises(ValidationFailed) as refused:
            notify.save_template(boss, {**own, "body": body})
        assert refused.value.details[0]["code"] == "value_in_push"
        with pytest.raises(ValidationFailed):
            notify.preview({**own, "body": body})
    notify.save_template(boss, {**own, "body": "স্টক ইনের উত্তর এসেছে।"})
    notify.save_template(boss, {**own, "lang": "en", "body": "Stock in was answered."})
    phone("sk.cml")
    told("br.stock_in.approved", subject_user_id="sk.cml")
    assert Delivery.objects.get(channel=PUSH).body in {"স্টক ইনের উত্তর এসেছে।", "Stock in was answered."}


# ---------------------------------------------------------------- the cost guard
def test_the_admin_is_warned_once_at_80_percent(org, django_capture_on_commit_callbacks):
    set_setting(org, "br.sms.daily_limit", 5)
    warned = Delivery.objects.filter(event_code="br.sms.near_limit", recipient__username="br.admin", channel=BELL)
    for n in range(5):
        with django_capture_on_commit_callbacks(execute=True):
            assert services.send_sms("01911000456", f"m{n}").status == "MOCKED"
        assert warned.count() == (1 if n >= 3 else 0)
    assert services.sms_today() == 5 and SmsDay.objects.get().messages == 5


def test_after_the_limit_only_codes_go(org, told):
    set_setting(org, "br.sms.daily_limit", 1)
    services.send_sms("01911000456", "one")
    assert told("br.stock_in.approved", subject_user_id="sk.cml") == {"sk.cml": {BELL}}
    row = Delivery.objects.get(channel=SMS)
    assert (row.status, row.error, row.attempts) == (DeliveryStatus.FAILED, "sms_limit", 1)
    set_setting(org, "br.otp.channel", "sms")
    SmsOutbox.objects.all().delete()
    OtpService().send("LOGIN", user=user("sk.cml"))
    assert SmsOutbox.objects.count() == 1 and services.sms_today() > 1


def test_a_long_message_counts_as_several_and_yesterday_does_not_count(org):
    services.send_sms("01911000456", "ক" * 71)
    assert services.sms_today() == 2
    SmsDay.objects.update(day="2026-01-01")
    assert services.sms_today() == 0


# ---------------------------------------------------------------- an install from before
def test_old_defaults_are_switched_off_and_the_admins_choice_stays(org, boss):  # noqa: F811
    MatrixCell.objects.create(event_code="br.pr.submitted", recipient_kind="APPROVER", channel=EMAIL, enabled=True)
    switch(boss, "br.audit.submitted", "APPROVER", EMAIL)  # the Admin wants this one
    importlib.import_module("apps.br_comms.migrations.0009_channel_rule").switch_off(django_apps, None)

    def is_on(code: str, kind: str) -> bool:
        return MatrixCell.objects.get(event_code=code, recipient_kind=kind, channel=EMAIL).enabled

    assert not is_on("br.pr.submitted", "APPROVER")
    assert is_on("br.audit.submitted", "APPROVER") and is_on("br.return.submitted", "SCOPE_POST:DEN")


def test_send_again_does_not_go_around_the_rule(told):
    device = phone("sk.cml")
    told("br.stock_in.approved", subject_user_id="sk.cml")
    row = Delivery.objects.get(channel=SMS)
    with pytest.raises(ValidationFailed):
        notify.resend(row)
    device.delete()  # the app is gone since: now the SMS may go
    assert notify.resend(row).status == DeliveryStatus.PENDING
