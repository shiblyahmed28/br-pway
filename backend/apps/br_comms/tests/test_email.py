"""2.1: e-mail through Django's mail layer, the Mailpit and Gmail modes, and the daily cap guard."""

from datetime import timedelta

import pytest
from django.core import mail
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

from apps.br_comms import services
from apps.br_comms.adapters import NotConfigured
from apps.br_comms.adapters.email import EmailAdapter, decode_attachments, encode_attachments
from apps.br_comms.models import EmailOutbox, EmailStatus
from core.common import events
from core.common.exceptions import ValidationFailed
from core.settings_registry import services as settings_services
from core.settings_registry.registry import Level

pytestmark = pytest.mark.django_db


def set_cap(org, value: int) -> None:
    from core.accounts.models import User

    boss = User.objects.create(keycloak_sub="sub-cap-boss", username="cap-boss", is_super_admin=True)
    settings_services.change_setting(boss, org, "br.email.daily_cap", Level.ORGANIZATION, value, "test")


def test_mailpit_mode_uses_host_mailpit_1025_without_tls():
    options = EmailAdapter("mailpit").connection_options()
    assert (options["host"], options["port"], options["use_tls"], options["username"]) == ("mailpit", 1025, False, "")


def test_gmail_mode_reads_the_environment_values(settings):
    settings.EMAIL_HOST, settings.EMAIL_PORT, settings.EMAIL_USE_TLS = "smtp.gmail.com", 587, True
    settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD = "me@gmail.com", "app-password"
    options = EmailAdapter("gmail").connection_options()
    assert (options["host"], options["port"], options["use_tls"]) == ("smtp.gmail.com", 587, True)
    assert (options["username"], options["password"]) == ("me@gmail.com", "app-password")


def test_gmail_mode_without_credentials_is_not_configured(settings):
    settings.EMAIL_HOST_USER = settings.EMAIL_HOST_PASSWORD = ""
    with pytest.raises(NotConfigured, match="EMAIL_HOST_PASSWORD"):
        EmailAdapter("gmail").connection_options()


def test_an_unknown_mode_is_refused():
    with pytest.raises(NotConfigured, match="EMAIL_MODE"):
        EmailAdapter("carrier-pigeon")


def test_the_adapter_sends_text_html_and_attachments():
    result = EmailAdapter("mailpit").send(
        "to@example.com", "Subject", "plain", "<b>html</b>", [("a.txt", "text/plain", b"hello")]
    )
    sent = mail.outbox[0]
    assert (sent.to, sent.subject, sent.body) == (["to@example.com"], "Subject", "plain")
    assert isinstance(sent, EmailMultiAlternatives)
    assert sent.alternatives[0][0] == "<b>html</b>" and sent.attachments[0][0] == "a.txt"
    assert sent.extra_headers["Message-ID"] == result.message_id


def test_attachments_survive_the_queue_encoding():
    stored = encode_attachments([("a.bin", "application/octet-stream", b"\x00\xff")])
    assert decode_attachments(stored) == [("a.bin", "application/octet-stream", b"\x00\xff")]


def test_send_email_records_a_sent_row_without_the_body(org):
    row = services.send_email("to@example.com", "Hello", "secret body 123456")
    assert row.status == EmailStatus.SENT and row.mode == "mailpit" and row.sent_at and row.message_id
    assert row.text == "" and row.html == ""  # the body is not kept once it is gone
    assert len(mail.outbox) == 1 and services.sent_today() == 1


def test_a_bad_address_is_refused(org):
    with pytest.raises(ValidationFailed):
        services.send_email("not-an-address", "s", "t")
    assert not EmailOutbox.objects.exists()


def test_an_unusable_mode_leaves_a_failed_row(org, settings):
    settings.EMAIL_MODE = "gmail"
    settings.EMAIL_HOST_USER = settings.EMAIL_HOST_PASSWORD = ""
    row = services.send_email("to@example.com", "s", "t")
    assert row.status == EmailStatus.FAILED and "app password" in row.error and not mail.outbox


def test_a_transport_error_leaves_a_failed_row_with_the_class_name_only(org, monkeypatch):
    def boom(self, *args, **kwargs):
        raise ConnectionRefusedError("connect to mailpit:1025 failed for to@example.com")

    monkeypatch.setattr(EmailAdapter, "send", boom)
    row = services.send_email("to@example.com", "s", "t")
    assert row.status == EmailStatus.FAILED and row.error == "ConnectionRefusedError"


# ---- the cap guard
def test_over_the_cap_a_mail_is_queued_for_tomorrow_and_the_admin_is_warned(org, django_capture_on_commit_callbacks):
    set_cap(org, 2)
    seen = []
    events.subscribe(services.CAP_REACHED, lambda **payload: seen.append(payload))
    try:
        with django_capture_on_commit_callbacks(execute=True):
            first = services.send_email("a@example.com", "1", "t")
            second = services.send_email("b@example.com", "2", "t")
            third = services.send_email("c@example.com", "3", "body for later", "<p>h</p>")
            fourth = services.send_email("d@example.com", "4", "t")
    finally:
        events.clear_subscribers()
    assert [first.status, second.status] == [EmailStatus.SENT, EmailStatus.SENT]
    assert third.status == fourth.status == EmailStatus.QUEUED
    assert third.send_on == timezone.localdate() + timedelta(days=1)
    assert third.text == "body for later" and len(mail.outbox) == 2  # kept until it goes
    assert len(seen) == 1 and seen[0]["cap"] == 2  # one warning for the day, not one per mail


def test_queued_mails_go_when_their_day_comes_and_only_as_far_as_the_cap_allows(org):
    set_cap(org, 2)
    for n in range(5):
        services.send_email(f"u{n}@example.com", f"s{n}", "t")  # 2 sent, 3 queued
    assert services.send_queued() == 0  # their day is tomorrow
    EmailOutbox.objects.filter(status=EmailStatus.QUEUED).update(send_on=timezone.localdate())
    EmailOutbox.objects.filter(status=EmailStatus.SENT).update(sent_at=timezone.now() - timedelta(days=1))
    assert services.send_queued() == 2  # the cap is 2 a day
    assert EmailOutbox.objects.filter(status=EmailStatus.QUEUED).count() == 1
    assert services.send_queued() == 0  # today's room is used
    sent = EmailOutbox.objects.filter(status=EmailStatus.SENT).order_by("-sent_at")[:2]
    assert all(r.text == "" for r in sent)


def test_only_todays_sent_mails_count(org):
    set_cap(org, 1)
    services.send_email("a@example.com", "s", "t")
    EmailOutbox.objects.update(sent_at=timezone.now() - timedelta(days=2))
    assert services.sent_today() == 0
    assert services.send_email("b@example.com", "s", "t").status == EmailStatus.SENT


def test_failed_mails_do_not_use_up_the_cap(org, monkeypatch):
    set_cap(org, 1)
    monkeypatch.setattr(EmailAdapter, "send", lambda self, *a, **k: (_ for _ in ()).throw(OSError("down")))
    assert services.send_email("a@example.com", "s", "t").status == EmailStatus.FAILED
    monkeypatch.undo()
    assert services.send_email("b@example.com", "s", "t").status == EmailStatus.SENT


def test_the_default_cap_is_450(org):
    assert services.daily_cap() == 450


def test_the_beat_job_sends_the_queue(org):
    from apps.br_comms.tasks import send_queued_emails

    assert send_queued_emails() == 0


def test_the_mail_test_command_reports_what_happened(org, capsys):
    from django.core.management import CommandError, call_command

    call_command("mail_test", "--to", "me@example.com")
    assert "sent in mailpit mode" in capsys.readouterr().out and mail.outbox[0].to == ["me@example.com"]
    from django.conf import settings

    settings.EMAIL_MODE = "gmail"
    settings.EMAIL_HOST_USER = settings.EMAIL_HOST_PASSWORD = ""
    with pytest.raises(CommandError, match="not sent"):
        call_command("mail_test", "--to", "me@example.com")
