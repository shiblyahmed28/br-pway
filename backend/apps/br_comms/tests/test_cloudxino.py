"""D-BR-084: the CloudXino gateway. No test calls it: the HTTP opener is replaced."""

from __future__ import annotations

import io
import json
import urllib.error
from email.message import Message
from types import SimpleNamespace
from typing import Any

import pytest
from django.core.management import CommandError, call_command

from apps.br_comms.adapters import NotConfigured
from apps.br_comms.adapters.sms import cloudxino, get_sms_adapter
from apps.br_comms.adapters.sms.base import SmsResult

TO, OK = "+8801730000228", {"segments": 2, "messages": [{"id": "m-1", "status": "queued"}], "rejected": []}


@pytest.fixture
def gateway(settings, monkeypatch):
    """Answers in order: a dict is a 202, (status, body) an HTTP error, an exception is raised."""
    settings.SMS_PROVIDER, settings.SMS_API_KEY, settings.SMS_API_SECRET = "cloudxino", "key-1", "secret-1"
    seen: list[Any] = []
    answers: list[Any] = []

    def open_(request, timeout):
        seen.append(request)
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, tuple):
            status, body = answer
            raise urllib.error.HTTPError(request.full_url, status, "", Message(), io.BytesIO(json.dumps(body).encode()))
        return io.BytesIO(json.dumps(answer).encode())

    monkeypatch.setattr(cloudxino, "_opener", SimpleNamespace(open=open_))
    return SimpleNamespace(seen=seen, answers=answers)


def send(sender="BR PWAY"):
    return get_sms_adapter().send(TO, "আপনার কোড ১২৩৪৫৬", sender)


def test_a_message_goes_out_as_the_documentation_says(gateway):
    gateway.answers.append(OK)
    assert send() == SmsResult("SENT", "cloudxino", "m-1", 2)
    (request,) = gateway.seen
    assert (request.method, request.full_url) == ("POST", "https://sms.cloudxino.com/api/v1/sms/send")
    assert (request.get_header("X-api-key"), request.get_header("X-api-secret")) == ("key-1", "secret-1")
    assert json.loads(request.data) == {"to": ["8801730000228"], "message": "আপনার কোড ১২৩৪৫৬", "from": "BR PWAY"}


def test_a_sender_id_that_is_not_approved_falls_back_to_the_accounts_own(gateway):
    gateway.answers += [(403, {"error": "sender_id_not_allowed"}), OK]
    assert send().status == "SENT" and "from" not in json.loads(gateway.seen[1].data)


@pytest.mark.parametrize(
    ("answer", "code", "retry"),
    [
        ((401, {"error": {"code": "unauthorized"}}), "unauthorized", False),
        ((403, {"code": "ip_not_whitelisted"}), "ip_not_whitelisted", False),
        ((400, {"error": "validation_error"}), "validation_error", False),
        ((402, {"error": "insufficient_balance"}), "insufficient_balance", True),
        ((429, {"error": "rate_limited"}), "rate_limited", True),
        ((502, ["proxy"]), "http_502", True),
        (urllib.error.URLError(ConnectionRefusedError()), "no_connection", True),
        (urllib.error.URLError(TimeoutError()), "no_connection", False),
        (TimeoutError(), "no_answer", False),  # the gateway may have taken it: never sent twice
        ({"messages": [], "rejected": [{"to": "x"}]}, "rejected", False),
    ],
)
def test_a_failure_names_its_reason_and_says_if_a_second_try_is_safe(gateway, caplog, answer, code, retry):
    gateway.answers.append(answer)
    result = send()
    assert (result.status, result.error, result.retry) == ("FAILED", code, retry)
    assert "1730000228" not in caplog.text and "১২৩৪৫৬" not in caplog.text and "secret-1" not in caplog.text


def test_without_the_secret_nothing_is_sent(gateway, settings):
    settings.SMS_API_SECRET = ""
    with pytest.raises(NotConfigured, match="SMS_API_SECRET"):
        send()
    assert not gateway.seen


def test_sms_check_shows_the_balance_and_sends_nothing(gateway, capsys):
    gateway.answers += [{"balance": "99.65", "currency": "BDT"}, {"sender_ids": ["BRAND"]}, (401, {})]
    call_command("sms_check")
    out = capsys.readouterr().out
    assert "99.65" in out and "BRAND" in out and [r.method for r in gateway.seen] == ["GET", "GET"]
    with pytest.raises(CommandError):
        call_command("sms_check")


def test_sms_check_sends_one_real_sms_when_a_number_is_given(org, gateway, settings, capsys):
    gateway.answers += [{"balance": "99.65"}, {"sender_ids": []}, OK]
    call_command("sms_check", to="01730000228")
    assert "One SMS sent by cloudxino" in capsys.readouterr().out and gateway.seen[-1].get_method() == "POST"
    gateway.answers += [{}, {}]
    with pytest.raises(CommandError, match="mobile"):
        call_command("sms_check", to="12")
    settings.SMS_API_KEY = ""
    with pytest.raises(CommandError, match="SMS_API_KEY not set"):
        call_command("sms_check", to="01730000228")
    settings.SMS_PROVIDER = "mock"
    with pytest.raises(CommandError, match="SMS_PROVIDER=mock"):
        call_command("sms_check", to="01730000228")
