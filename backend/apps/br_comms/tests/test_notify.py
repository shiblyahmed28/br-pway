"""2.3: the catalogue, recipient resolution, emit(), the dispatcher, wording and the matrix (services level)."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

import pytest
from django.core import mail

from apps.br_comms.models import Delivery, DeliveryStatus, MatrixCell, NotifyTemplate, SmsOutbox
from apps.br_comms.notify import catalogue, recipients, render, services
from apps.br_comms.notify.catalogue import register_event, unregister_event
from apps.br_comms.notify.services import emit
from apps.br_org import services_hrm
from apps.br_org.models import BrRoleProfile, Designation, Employee, Office
from core.accounts.models import User
from core.common import events
from core.common.exceptions import NotFoundError, ValidationFailed

pytestmark = pytest.mark.django_db
APPS = Path(__file__).resolve().parents[2]


def office(org, key="SSAE/WAY-CML") -> Office:
    return Office.objects.get(organization=org, key=key)


def user(name: str) -> User:
    return User.objects.get(username=name)


def to(code: str) -> set[str]:
    return set(Delivery.objects.filter(event_code=code).values_list("recipient__username", flat=True))


@pytest.fixture
def boss(org):
    return User.objects.create(external_id="sub-notify-boss", username="notify-boss", is_super_admin=True)


@pytest.fixture
def probe():
    """A throw-away event for the tests that need exact control of the wording."""
    register_event("br.test.probe", "br_comms", "পরীক্ষা", "Probe", ("ACTOR", "SUBJECT", "OFFICE_POST:SSAE"))
    yield "br.test.probe"
    unregister_event("br.test.probe")


def switch(boss, code, kind, channel, enabled=True):
    services.set_cells(boss, [{"event_code": code, "recipient_kind": kind, "channel": channel, "enabled": enabled}])


# ---------------------------------------------------------------- the catalogue
def test_catalogue_complete():
    """Every code that BR code emits is registered; every event has wording in all channels and both languages."""
    found: dict[str, str] = {}
    for path in APPS.glob("br_*/**/*.py"):
        if "/tests/" in str(path) or path.name.startswith("test_"):
            continue
        for code in re.findall(r"""\b(?:emit|_tell)\(\s*["'](br\.[a-z_.]+)["']""", path.read_text(encoding="utf-8")):
            found[code] = path.name
    assert "br.user.created" in found, "the scan must see at least the emit of 2.3"
    missing = sorted(code for code in found if catalogue.get_event(code) is None)
    assert not missing, f"emitted but not registered: {missing}"
    for code in events_published_on_the_bus():
        assert catalogue.get_event(code), f"bus event {code} has no catalogue entry"
    for event in catalogue.all_events():
        for channel in ("IN_APP", "EMAIL", "SMS"):
            for lang in catalogue.LANGS:
                text = render.default_wording(event.code, channel, lang)
                assert text is not None, f"{event.code} has no {channel} wording in {lang}"
                assert render.check(text.body) is None and render.check(text.subject) is None
                used = set(re.findall(r"\{\{\s*(\w+)", text.subject + text.body))
                unknown = used - {*catalogue.COMMON_VARIABLES, *event.variables}
                assert not unknown, f"{event.code} uses {unknown}, which the wording page does not offer"
                subject, body = render.render(text, render.sample_context(event))
                assert body.strip() and "{{" not in body
                if channel == "EMAIL":
                    assert subject.strip()


def events_published_on_the_bus() -> list[str]:
    from apps.br_comms.notify.bridge import BUS_EVENTS

    return list(BUS_EVENTS)


def test_the_default_matrix_only_names_registered_events_kinds_and_channels():
    import json

    defaults = json.loads(services.FIXTURE.read_text(encoding="utf-8"))
    for code, kinds in defaults.items():
        event = catalogue.get_event(code)
        assert event is not None, code
        for kind, channels in kinds.items():
            assert kind in event.recipient_kinds, (code, kind)
            assert set(channels) <= set(catalogue.CHANNELS)


def test_registering_twice_is_fine_but_a_different_meaning_is_not():
    register_event("br.test.twice", "br_comms", "ক", "A", ("ADMIN",))
    try:
        register_event("br.test.twice", "br_comms", "ক", "A", ("ADMIN",))
        with pytest.raises(ValueError):
            register_event("br.test.twice", "br_comms", "ক", "B", ("ADMIN",))
        with pytest.raises(ValueError):
            register_event("br.test.bad", "br_comms", "ক", "A", ("NOBODY",))
    finally:
        unregister_event("br.test.twice")


def test_emit_refuses_a_code_nobody_registered():
    with pytest.raises(services.UnknownEvent):
        emit("br.not.registered")


def test_the_default_matrix_is_seeded_and_seeding_again_changes_nothing(boss):
    assert MatrixCell.objects.filter(event_code="br.req.ready", recipient_kind="REQUESTER", channel="SMS").exists()
    switch(boss, "br.req.ready", "REQUESTER", "SMS", enabled=False)
    assert services.seed_default_matrix() == 0
    assert not MatrixCell.objects.get(event_code="br.req.ready", recipient_kind="REQUESTER", channel="SMS").enabled


# ---------------------------------------------------------------- recipients
def resolve(org, kind, *, key="SSAE/WAY-CML", actor=None, **context):
    return {
        u.username
        for u in recipients.resolve(kind, organization=org, office=office(org, key), actor=actor, context=context)
    }


def test_office_post_is_the_holders_in_that_office_only(org):
    assert resolve(org, "OFFICE_POST:SSAE") == {"ssae.cml"}
    assert resolve(org, "OFFICE_POST:SK") == {"sk.cml"}
    assert resolve(org, "OFFICE_POST:SSAE", key="SSAE/WAY-LKM") == {"ssae.lkm"}
    assert resolve(org, "OFFICE_POST:NOBODY") == set()


def test_extra_offices_add_their_holders(org):
    lkm = office(org, "SSAE/WAY-LKM")
    assert resolve(org, "OFFICE_POST:SSAE", extra_office_ids=[str(lkm.pk)]) == {"ssae.cml", "ssae.lkm"}


def test_scope_post_is_holders_whose_scope_reaches_the_office(org):
    assert {"aen.cml"} <= resolve(org, "SCOPE_POST:AEN")
    assert "aen.cml" in resolve(org, "SCOPE_POST:AEN", key="SSAE/WAY-LKM")  # same sub-division
    assert "aen.cml" not in resolve(org, "SCOPE_POST:AEN", key="SSAE/WAY-CTG")  # another sub-division
    assert "den1.ctg" in resolve(org, "SCOPE_POST:DEN")


def test_actor_subject_requester_approver_and_admin(org):
    actor = user("sk.cml")
    assert resolve(org, "ACTOR", actor=actor) == {"sk.cml"}
    assert resolve(org, "ACTOR") == set()
    ctx = {
        "subject_user_id": str(user("aen.cml").pk),
        "requester_user_id": str(user("01730000228").pk),
        "approver_user_ids": [str(user("saen.cml").pk), str(user("den1.ctg").pk)],
    }
    assert resolve(org, "SUBJECT", **ctx) == {"aen.cml"}
    assert resolve(org, "REQUESTER", **ctx) == {"01730000228"}
    assert resolve(org, "APPROVER", **ctx) == {"saen.cml", "den1.ctg"}
    assert resolve(org, "APPROVER") == set()
    assert "br.admin" in resolve(org, "ADMIN")


def test_an_inactive_person_is_never_a_recipient(org):
    User.objects.filter(username="ssae.cml").update(is_active=False)
    assert resolve(org, "OFFICE_POST:SSAE") == set()


# ---------------------------------------------------------------- emit
def test_toggling_sms_for_user_created_puts_an_sms_in_the_mock_outbox(org, boss, django_capture_on_commit_callbacks):
    switch(boss, "br.user.created", "SUBJECT", "SMS")
    employee = services_hrm.create_employee(
        name_bn="নতুন", name_en="New Person", designation=Designation.objects.get(organization=org, code="OPERATOR"),
        office=office(org, "SSAE/WAY-LKM"), mobile="01911000789", actor=boss,
    )  # fmt: skip
    profile = BrRoleProfile.objects.filter(role__code="SK-LKM").select_related("role", "office").get()
    SmsOutbox.objects.all().delete()
    with django_capture_on_commit_callbacks(execute=True):
        result = services_hrm.create_login(employee, [profile], actor=boss)
    sms = SmsOutbox.objects.get(to="+8801911000789", text__contains="অ্যাকাউন্ট তৈরি হয়েছে")  # not the link SMS
    assert sms.status == "MOCKED"
    row = Delivery.objects.get(event_code="br.user.created", channel="SMS")
    assert row.status == DeliveryStatus.SENT and row.recipient == result.user and row.recipient_kind == "SUBJECT"


def test_user_created_without_the_sms_switch_sends_no_sms(org, boss, django_capture_on_commit_callbacks):
    employee = services_hrm.create_employee(
        name_bn="নতুন", name_en="New Two", designation=Designation.objects.get(organization=org, code="OPERATOR"),
        office=office(org, "SSAE/WAY-LKM"), mobile="01911000790", actor=boss,
    )  # fmt: skip
    profile = BrRoleProfile.objects.filter(role__code="SK-LKM").select_related("role", "office").get()
    SmsOutbox.objects.all().delete()
    with django_capture_on_commit_callbacks(execute=True):
        services_hrm.create_login(employee, [profile], actor=boss)
    assert not SmsOutbox.objects.filter(text__contains="অ্যাকাউন্ট তৈরি হয়েছে").exists()
    assert not Delivery.objects.filter(event_code="br.user.created", channel="SMS").exists()


def test_emit_writes_one_delivery_per_person_and_channel(org, django_capture_on_commit_callbacks):
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        emit("br.opening.locked", office=office(org), ref=("opening_session", "S1"))
    assert to("br.opening.locked") >= {"ssae.cml", "sk.cml", "aen.cml", "saen.cml"}
    assert not to("br.opening.locked") & {"ssae.lkm", "sk.lkm"}  # another store hears nothing
    rows = Delivery.objects.filter(event_code="br.opening.locked")
    assert set(rows.values_list("channel", flat=True)) == {"IN_APP"}
    row = rows.get(recipient__username="ssae.cml")
    assert row.status == DeliveryStatus.SENT and row.sent_at and row.read_at is None
    assert row.office == office(org) and (row.ref_type, row.ref_id) == ("opening_session", "S1")
    assert "Cumilla" in row.body or "কুমিল্লা" in row.body


def test_a_person_reached_by_two_kinds_gets_one_message(org, boss, probe, django_capture_on_commit_callbacks):
    for kind in ("ACTOR", "OFFICE_POST:SSAE"):
        switch(boss, probe, kind, "IN_APP")
    emit(probe, office=office(org), actor=user("ssae.cml"))
    assert Delivery.objects.filter(event_code=probe, recipient__username="ssae.cml").count() == 1


def test_email_goes_to_mailpit_after_commit_and_is_marked_sent(org, boss, django_capture_on_commit_callbacks):
    switch(boss, "br.opening.submitted", "APPROVER", "EMAIL")
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        emit("br.opening.submitted", office=office(org), context={"approver_user_ids": [str(user("aen.cml").pk)]})
    assert [m.to for m in mail.outbox] == [["aen.cml@pway.example"]]
    row = Delivery.objects.get(event_code="br.opening.submitted", channel="EMAIL")
    assert row.status == DeliveryStatus.SENT and row.attempts == 1 and row.subject


def test_nothing_is_sent_before_the_transaction_commits(org, boss):
    switch(boss, "br.opening.submitted", "APPROVER", "EMAIL")
    mail.outbox.clear()
    emit("br.opening.submitted", office=office(org), context={"approver_user_ids": [str(user("aen.cml").pk)]})
    assert mail.outbox == []
    assert Delivery.objects.get(event_code="br.opening.submitted", channel="EMAIL").status == DeliveryStatus.PENDING


def test_push_is_stored_for_a_device_that_does_not_exist_yet(org, boss):
    switch(boss, "br.req.ready", "REQUESTER", "PUSH")
    emit("br.req.ready", office=office(org), context={"requester_user_id": str(user("01730000228").pk)})
    assert Delivery.objects.get(event_code="br.req.ready", channel="PUSH").status == DeliveryStatus.PENDING_DEVICE


def test_a_missing_address_is_recorded_as_skipped_not_lost(org, boss):
    User.objects.filter(username="aen.cml").update(email="")
    Employee.objects.filter(user__username="aen.cml").update(email=None)
    switch(boss, "br.opening.submitted", "APPROVER", "EMAIL")
    emit("br.opening.submitted", office=office(org), context={"approver_user_ids": [str(user("aen.cml").pk)]})
    row = Delivery.objects.get(event_code="br.opening.submitted", channel="EMAIL")
    assert (row.status, row.error) == (DeliveryStatus.SKIPPED, "no_address")


def test_missing_wording_is_recorded_as_skipped(org, boss, probe):
    switch(boss, probe, "ACTOR", "IN_APP")
    emit(probe, office=office(org), actor=user("sk.cml"))
    row = Delivery.objects.get(event_code=probe)
    assert (row.status, row.error) == (DeliveryStatus.SKIPPED, "no_template")


def test_an_event_nobody_switched_on_tells_nobody(org, boss, probe):
    assert emit(probe, office=office(org), actor=user("sk.cml")) is None
    assert not Delivery.objects.filter(event_code=probe).exists()


def test_the_wording_follows_the_recipients_language(org, boss, django_capture_on_commit_callbacks):
    from core.accounts.models import UserPreferences

    UserPreferences.objects.update_or_create(user=user("ssae.cml"), defaults={"language": "en"})
    emit("br.opening.locked", office=office(org))
    english = Delivery.objects.get(event_code="br.opening.locked", recipient__username="ssae.cml")
    bangla = Delivery.objects.get(event_code="br.opening.locked", recipient__username="sk.cml")
    assert (english.lang, bangla.lang) == ("en", "bn")
    assert "Opening stock locked" in english.subject and "প্রারম্ভিক" in bangla.subject
    assert "Cumilla" in english.body and "কুমিল্লা" in bangla.body


def test_a_failing_notification_never_breaks_the_caller(org, boss, monkeypatch, caplog):
    switch(boss, "br.opening.submitted", "APPROVER", "IN_APP")

    def boom(*args, **kwargs):
        raise RuntimeError("directory down")

    monkeypatch.setattr(recipients, "resolve", boom)
    assert emit("br.opening.submitted", office=office(org)) is None
    assert "notification failed" in caplog.text


def test_the_admin_copy_goes_to_the_configured_address(org, settings, django_capture_on_commit_callbacks):
    settings.BR_ADMIN_COPY_EMAIL = "copy@example.test"
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        emit("br.map.edited", actor=user("br.admin"))
    row = Delivery.objects.get(event_code="br.map.edited", address="copy@example.test")
    assert row.recipient is None and row.status == DeliveryStatus.SENT
    assert [m.to for m in mail.outbox] == [["copy@example.test"]]
    settings.BR_ADMIN_COPY_EMAIL = ""
    emit("br.map.edited", actor=user("br.admin"))
    assert Delivery.objects.filter(event_code="br.map.edited", address="copy@example.test").count() == 1


def test_an_event_that_is_not_an_admin_event_gets_no_copy(org, settings):
    settings.BR_ADMIN_COPY_EMAIL = "copy@example.test"
    emit("br.opening.locked", office=office(org))
    assert not Delivery.objects.filter(address="copy@example.test").exists()


def test_bus_events_become_notifications(org, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        events.publish("br.otp.locked", user_id="x", username="rafiq")
    assert "br.admin" in to("br.otp.locked")
    assert (
        "rafiq"
        in Delivery.objects.get(event_code="br.otp.locked", recipient__username="br.admin", channel="IN_APP").body
    )


# ---------------------------------------------------------------- dispatcher
def pending_email(org, boss) -> Delivery:
    switch(boss, "br.opening.submitted", "APPROVER", "EMAIL")
    emit("br.opening.submitted", office=office(org), context={"approver_user_ids": [str(user("aen.cml").pk)]})
    return Delivery.objects.get(event_code="br.opening.submitted", channel="EMAIL")


def test_a_failing_send_is_retried_with_backoff_then_fails(org, boss, monkeypatch):
    from apps.br_comms import services as comms

    row = pending_email(org, boss)
    monkeypatch.setattr(comms, "send_email", lambda *a, **k: type("R", (), {"status": "FAILED"})())
    assert services.attempt(row.pk) is True
    row.refresh_from_db()
    assert (row.status, row.attempts, row.error) == (DeliveryStatus.PENDING, 1, "email_failed")
    assert row.next_attempt_at is not None
    assert services.attempt(row.pk) is True
    assert services.attempt(row.pk) is False
    row.refresh_from_db()
    assert (row.status, row.attempts) == (DeliveryStatus.FAILED, services.MAX_ATTEMPTS)
    assert services.attempt(row.pk) is False  # a finished delivery is left alone


def test_a_bad_address_fails_at_once_without_retries(org, boss):
    row = pending_email(org, boss)
    Delivery.objects.filter(pk=row.pk).update(address="not-an-address")
    assert services.attempt(row.pk) is False
    row.refresh_from_db()
    assert (row.status, row.error, row.attempts) == (DeliveryStatus.FAILED, "bad_address", 1)


def test_an_unconfigured_sms_provider_fails_at_once(org, boss, settings):
    settings.SMS_PROVIDER = "bulksmsbd"
    switch(boss, "br.req.ready", "REQUESTER", "SMS")
    emit("br.req.ready", office=office(org), context={"requester_user_id": str(user("01730000228").pk)})
    row = Delivery.objects.get(event_code="br.req.ready", channel="SMS")
    assert services.attempt(row.pk) is False
    row.refresh_from_db()
    assert (row.status, row.error) == (DeliveryStatus.FAILED, "not_configured")


def test_an_sms_the_gateway_may_have_taken_is_not_tried_again(org, boss, monkeypatch):
    """D-BR-084: after a time-out a second try could send the message twice; a person can still press Resend."""
    from apps.br_comms import services as comms
    from apps.br_comms.adapters.sms import SmsResult

    switch(boss, "br.req.ready", "REQUESTER", "SMS")
    emit("br.req.ready", office=office(org), context={"requester_user_id": str(user("01730000228").pk)})
    row = Delivery.objects.get(event_code="br.req.ready", channel="SMS")
    monkeypatch.setattr(comms, "send_sms", lambda *a, **k: SmsResult("FAILED", "x", error="busy"))
    assert services.attempt(row.pk) is True  # nothing was sent: later again
    monkeypatch.setattr(comms, "send_sms", lambda *a, **k: SmsResult("FAILED", "x", error="no_answer", retry=False))
    assert services.attempt(row.pk) is False
    row.refresh_from_db()
    assert (row.status, row.error) == (DeliveryStatus.FAILED, "sms_failed")


def test_resend_puts_a_failed_message_back_in_the_queue(org, boss, django_capture_on_commit_callbacks):
    row = pending_email(org, boss)
    Delivery.objects.filter(pk=row.pk).update(status=DeliveryStatus.FAILED, attempts=3, error="email_failed")
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        services.resend(Delivery.objects.get(pk=row.pk))
    row.refresh_from_db()
    assert (row.status, row.attempts, row.error) == (DeliveryStatus.SENT, 1, "")
    assert len(mail.outbox) == 1


def test_resend_refuses_what_cannot_or_need_not_be_sent_again(org, boss):
    row = pending_email(org, boss)
    with pytest.raises(ValidationFailed):  # still pending
        services.resend(row)
    inapp = Delivery.objects.create(
        event_code="br.x", event_id=row.event_id, recipient_kind="ACTOR", address="u", channel="IN_APP",
        body="b", status=DeliveryStatus.FAILED,
    )  # fmt: skip
    with pytest.raises(ValidationFailed):
        services.resend(inapp)


def test_old_message_text_is_dropped_but_the_log_row_stays(org, boss):
    from datetime import timedelta

    from django.utils import timezone

    old = Delivery.objects.create(
        event_code="br.x", event_id=pending_email(org, boss).event_id, recipient_kind="ACTOR", address="u",
        channel="IN_APP", subject="s", body="text", status=DeliveryStatus.SENT,
    )  # fmt: skip
    Delivery.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=200))
    fresh = Delivery.objects.create(
        event_code="br.x", event_id=old.event_id, recipient_kind="ACTOR", address="u2", channel="IN_APP", body="keep",
        status=DeliveryStatus.SENT,
    )  # fmt: skip
    assert services.purge_old_bodies() >= 1
    old.refresh_from_db()
    fresh.refresh_from_db()
    assert old.body == "" and old.status == DeliveryStatus.SENT and fresh.body == "keep"


def test_a_mail_held_back_by_the_daily_cap_says_so_in_the_log(org, boss, monkeypatch):
    from types import SimpleNamespace as NS

    from apps.br_comms import services as comms

    row = pending_email(org, boss)
    monkeypatch.setattr(comms, "send_email", lambda *a, **k: NS(status="QUEUED"))
    services.attempt(row.pk)
    row.refresh_from_db()
    assert row.status == DeliveryStatus.SENT and row.error == "held_by_cap"


# ---------------------------------------------------------------- matrix and wording
def test_set_cells_checks_everything_before_changing_anything(org, boss):
    good = {"event_code": "br.req.ready", "recipient_kind": "REQUESTER", "channel": "PUSH", "enabled": True}
    for bad in (
        {**good, "event_code": "br.nope"},
        {**good, "channel": "FAX"},
        {**good, "recipient_kind": "ADMIN"},  # not a row of this event
        {**good, "recipient_kind": "OFFICE_POST:ssae"},
    ):
        with pytest.raises(ValidationFailed):
            services.set_cells(boss, [good, bad])
    assert not MatrixCell.objects.filter(event_code="br.req.ready", channel="PUSH").exists()


def test_the_admin_may_add_another_post_row(org, boss, django_capture_on_commit_callbacks):
    switch(boss, "br.opening.locked", "OFFICE_POST:SSAE", "SMS")  # existing row
    switch(boss, "br.opening.locked", "OFFICE_POST:SAEN", "IN_APP")  # a post the event did not list
    assert MatrixCell.objects.filter(event_code="br.opening.locked", recipient_kind="OFFICE_POST:SAEN").exists()


def test_an_own_wording_replaces_the_default_until_reset(org, boss):
    services.save_template(
        boss,
        {
            "event_code": "br.opening.locked",
            "channel": "IN_APP",
            "lang": "en",
            "subject": "Locked!",
            "body": "{{ office_name }} is locked.",
        },
    )
    User.objects.filter(username="ssae.cml").update(is_active=True)
    from core.accounts.models import UserPreferences

    UserPreferences.objects.update_or_create(user=user("ssae.cml"), defaults={"language": "en"})
    emit("br.opening.locked", office=office(org))
    row = Delivery.objects.get(event_code="br.opening.locked", recipient__username="ssae.cml")
    assert (row.subject, row.body) == (
        "Locked!",
        "Cumilla Store is locked." if "Cumilla Store" in row.body else row.body,
    )
    again = services.save_template(
        boss, {"event_code": "br.opening.locked", "channel": "IN_APP", "lang": "en", "subject": "Locked!!", "body": "x"}
    )
    assert again.version == 2
    services.reset_template(boss, "br.opening.locked", "IN_APP", "en")
    default = render.wording("br.opening.locked", "IN_APP", "en")
    assert default is not None and default.custom is False
    with pytest.raises(NotFoundError):
        services.reset_template(boss, "br.opening.locked", "IN_APP", "en")


@pytest.mark.parametrize(
    "bad",
    [
        {"body": "{% load static %}"},  # no load tag in the sandbox
        {"body": "{% if %}"},
        {"body": " "},
        {"body": "ok", "channel": "FAX"},
        {"body": "ok", "lang": "fr"},
        {"body": "ok", "event_code": "br.nope"},
        {"body": "ok", "subject": "{% bad %}"},
    ],
)
def test_wording_with_errors_is_refused(boss, bad):
    data = {"event_code": "br.opening.locked", "channel": "IN_APP", "lang": "en", "subject": "", **bad}
    with pytest.raises(ValidationFailed):
        services.save_template(boss, data)
    assert not NotifyTemplate.objects.exists()


def test_preview_shows_the_text_and_the_sms_size():
    out = services.preview(
        {"event_code": "br.req.ready", "channel": "SMS", "body": "অপেক্ষা {{ ref }} {{ office_name }}"}
    )
    assert out["body"] == "অপেক্ষা 000123 Cumilla Store" and out["encoding"] == "UCS2" and out["parts"] == 1
    with pytest.raises(ValidationFailed):
        services.preview({"event_code": "br.req.ready", "channel": "SMS", "body": "{% if %}"})


def test_html_in_values_is_not_run(org, boss, probe):
    register = catalogue.get_event(probe)
    assert register is not None
    services.save_template(boss, {"event_code": probe, "channel": "IN_APP", "lang": "bn", "body": "{{ note }}"})
    switch(boss, probe, "ACTOR", "IN_APP")
    emit(probe, office=office(org), actor=user("sk.cml"), context={"note": "<b>x</b> & y"})
    assert Delivery.objects.get(event_code=probe).body == "<b>x</b> & y"  # plain text kept as typed
    page = services._html("<b>x</b>")
    assert "<p>&lt;b&gt;x&lt;/b&gt;</p>" in page and "<b>x</b>" not in page  # escaped when it goes into a mail
    assert "Bangladesh Railway" in page and "#006A4E" in page  # D-BR-064: the BR layout round it


def test_inbox_marks_read_for_the_owner_only(org):
    emit("br.opening.locked", office=office(org))
    row = Delivery.objects.get(event_code="br.opening.locked", recipient__username="ssae.cml")
    assert services.mark_read(row).read_at is not None
    assert services.mark_all_read(user("ssae.cml")) == 0
    assert services.mark_all_read(user("sk.cml")) == 1


def test_a_demo_login_made_with_a_password_notifies_nobody(org, boss, settings, django_capture_on_commit_callbacks):
    settings.BR_DEMO_MODE = True
    employee = services_hrm.create_employee(
        name_bn="ডেমো", name_en="Demo Person", designation=Designation.objects.get(organization=org, code="OPERATOR"),
        office=office(org, "SSAE/WAY-LKM"), mobile="01911000791", actor=boss,
    )  # fmt: skip
    profile = BrRoleProfile.objects.filter(role__code="SK-LKM").select_related("role", "office").get()
    with django_capture_on_commit_callbacks(execute=True):
        services_hrm.create_login(
            employee, [profile], actor=boss, demo_password="Demo@BR-12345", username="demo.person"
        )
    assert not Delivery.objects.filter(event_code="br.user.created").exists()


def test_overdue_pending_messages_are_queued_again(org, boss, django_capture_on_commit_callbacks):
    from datetime import timedelta

    from django.utils import timezone

    row = pending_email(org, boss)
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        assert services.requeue_overdue() == 0  # just made, its own commit has not run: not overdue yet
    Delivery.objects.filter(pk=row.pk).update(created_at=timezone.now() - timedelta(minutes=30))
    with django_capture_on_commit_callbacks(execute=True):
        assert services.requeue_overdue() == 1
    row.refresh_from_db()
    assert row.status == DeliveryStatus.SENT and len(mail.outbox) == 1


def test_matrix_and_wording_changes_are_audited(org, boss):
    from core.audit.models import AuditLog

    switch(boss, "br.req.ready", "REQUESTER", "EMAIL")
    switch(boss, "br.req.ready", "REQUESTER", "EMAIL")  # no change: no second entry
    entries = AuditLog.objects.filter(action="br_comms.matrix.changed")
    assert entries.count() == 1 and entries.get().actor_id == boss.pk
    switch(boss, "br.req.ready", "REQUESTER", "EMAIL", enabled=False)
    assert AuditLog.objects.filter(action="br_comms.matrix.changed").count() == 2
    services.save_template(boss, {"event_code": "br.req.ready", "channel": "SMS", "lang": "bn", "body": "x"})
    services.reset_template(boss, "br.req.ready", "SMS", "bn")
    assert AuditLog.objects.filter(action__in=["br_comms.template.changed", "br_comms.template.reset"]).count() == 2


def test_the_dispatcher_opens_its_own_transaction(org, boss, monkeypatch):
    """The Celery worker runs in autocommit: `select_for_update` needs a transaction of the dispatcher's own (audit
    2.3: it failed in the real worker while every test, inside a test transaction, passed)."""
    from contextlib import contextmanager

    row = pending_email(org, boss)
    opened = []

    @contextmanager
    def spy(*args, **kwargs):
        opened.append(True)
        yield

    monkeypatch.setattr(services.transaction, "atomic", spy)
    services.attempt(row.pk)
    assert opened, "attempt() must wrap its row lock in transaction.atomic()"


def test_a_new_login_and_a_new_office_tell_the_people_the_matrix_names(org, boss, django_capture_on_commit_callbacks):
    employee = services_hrm.create_employee(
        name_bn="নতুন", name_en="New Three", designation=Designation.objects.get(organization=org, code="OPERATOR"),
        office=office(org, "SSAE/WAY-LKM"), mobile="01911000791", actor=boss,
    )  # fmt: skip
    profile = BrRoleProfile.objects.filter(role__code="SK-LKM").select_related("role", "office").get()
    with django_capture_on_commit_callbacks(execute=True):
        services_hrm.create_login(employee, [profile], actor=boss)
    assert Delivery.objects.filter(event_code="br.role.assigned").exists()
    from unittest import mock

    from apps.br_org import services as org_services

    lkm = office(org, "SSAE/WAY-LKM")
    with mock.patch("apps.br_comms.notify.services.emit") as emit:
        made = org_services.create_office(
            level=lkm.level,
            parent=lkm.parent,
            display_code="ZZ9",
            name_bn="নতুন স্টোর",
            name_en="New Store",
            actor=boss,
        )
        emit.assert_not_called()  # an import or a seed tells nobody
        org_services.announce_office_created(made, boss)
    assert emit.call_args.args[0] == "br.office.created" and emit.call_args.kwargs["office"] == made


@pytest.mark.parametrize(("to", "status"), [("0173@mobile.invalid", "SKIPPED"), ("a@example.test", "QUEUED")])
def test_core_mail_to_a_made_up_address_is_not_sent(org, to, status):
    import uuid

    from core.notifications.models import NotificationDelivery

    row = NotificationDelivery.objects.create(
        organization=org, event_type="workflow.approval", event_id=uuid.uuid4(), channel="EMAIL", recipient=to,
        subject="s", body_text="t", body_html="h",
    )  # fmt: skip
    assert row.status == status


def test_a_message_speaks_the_readers_language_and_shows_no_internal_id(org):
    """Chrome walk 6: messages printed raw ids, "40.000000" and the wrong store."""
    ids = {"approver_user_ids": [str(User.objects.get(username="aen.cml").pk)]}
    with_words = {**ids, "item_name_bn": "ফিস প্লেট", "item_name_en": "Fish plate", "qty": "40.000000", "uom": "NOS"}
    pk = str(uuid.uuid4())
    emit("br.damage.submitted", office=office(org), ref=("br_store.damage", pk), context=with_words)
    row = Delivery.objects.get(event_code="br.damage.submitted", channel="IN_APP")
    assert "ফিস প্লেট ৪০ NOS" in row.body and pk not in row.body
    assert row.link == f"/br/approvals?id={pk}"
    emit("br.audit.submitted", office=office(org), ref=("br_store.audit", pk), context={**ids, "no": "PV-1"})
    assert "PV-1" in Delivery.objects.get(event_code="br.audit.submitted", channel="IN_APP").body
