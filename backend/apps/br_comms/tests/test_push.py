"""14.5: the Firebase adapter and the phones. No test calls Google: the HTTP opener is replaced."""

from __future__ import annotations

import base64
import io
import json
import urllib.error
import urllib.parse
from datetime import timedelta
from email.message import Message
from types import SimpleNamespace
from typing import Any

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.core.exceptions import ImproperlyConfigured
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.br_comms import devices
from apps.br_comms.adapters import NotConfigured
from apps.br_comms.adapters.push import fcm, get_push_adapter
from apps.br_comms.models import PushDevice
from apps.br_comms.tests.helpers import make_person

pytestmark = pytest.mark.django_db
TOKEN = {"access_token": "at-1", "expires_in": 3600}
SENT = {"name": "projects/br-test/messages/m-1"}


def failure(status: int, code: str) -> tuple[int, dict[str, Any]]:
    detail = {"@type": "type.googleapis.com/google.firebase.fcm.v1.FcmError", "errorCode": code}
    return status, {"error": {"code": status, "status": "X", "details": [detail]}}


@pytest.fixture(scope="module")
def key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def google(settings, monkeypatch, tmp_path, key):
    """Answers in order: a dict is a 200, (status, body) an HTTP error, an exception is raised."""
    pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )  # fmt: skip
    path = tmp_path / "account.json"
    path.write_text(json.dumps({"project_id": "br-test", "client_email": "x@br-test", "private_key": pem.decode()}))
    settings.PUSH_PROVIDER, settings.FCM_SERVICE_ACCOUNT_FILE = "fcm", str(path)
    fcm.FcmPushAdapter._tokens.clear()
    seen: list[Any] = []
    answers: list[Any] = []

    class Answer(io.BytesIO):
        status = 200

    def open_(request, timeout):
        seen.append(request)
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, tuple):
            status, body = answer
            raise urllib.error.HTTPError(request.full_url, status, "", Message(), io.BytesIO(json.dumps(body).encode()))
        return Answer(json.dumps(answer).encode())

    monkeypatch.setattr(fcm, "_opener", SimpleNamespace(open=open_))
    yield SimpleNamespace(seen=seen, answers=answers, path=path)
    fcm.FcmPushAdapter._tokens.clear()


def push(token="phone-1"):
    return get_push_adapter().send(token, "P-Way MMS", "A paper is waiting for your answer.", {"link": "/br/approvals"})


def unpack(part: str) -> Any:
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


def test_a_push_goes_out_as_the_documentation_says(google, key):
    google.answers += [TOKEN, SENT]
    result = push()
    assert (result.status, result.provider, result.provider_id) == ("SENT", "fcm", "m-1")
    login, message = google.seen
    form = dict(urllib.parse.parse_qsl(login.data.decode()))
    assert login.full_url == "https://oauth2.googleapis.com/token"
    assert form["grant_type"] == "urn:ietf:params:oauth:grant-type:jwt-bearer"
    head, claims, signature = form["assertion"].split(".")
    assert unpack(head) == {"alg": "RS256", "typ": "JWT"}
    body = unpack(claims)
    assert body["iss"] == "x@br-test" and body["aud"] == login.full_url and body["exp"] - body["iat"] == 3600
    assert body["scope"] == "https://www.googleapis.com/auth/firebase.messaging"
    raw = base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4))
    key.public_key().verify(raw, f"{head}.{claims}".encode(), padding.PKCS1v15(), hashes.SHA256())  # raises if wrong
    assert message.full_url == "https://fcm.googleapis.com/v1/projects/br-test/messages:send"
    assert message.get_header("Authorization") == "Bearer at-1"
    assert json.loads(message.data)["message"] == {
        "token": "phone-1", "data": {"link": "/br/approvals"}, "android": {"priority": "HIGH"},
        "notification": {"title": "P-Way MMS", "body": "A paper is waiting for your answer."},
    }  # fmt: skip


def test_the_access_token_is_used_again_and_renewed_when_google_withdraws_it(google):
    google.answers += [TOKEN, SENT, SENT]
    push()
    push()
    assert len(google.seen) == 3  # one login for two messages
    google.answers += [(401, {}), {**TOKEN, "access_token": "at-2"}, SENT]
    assert push().status == "SENT"
    assert google.seen[-1].get_header("Authorization") == "Bearer at-2"


@pytest.mark.parametrize(
    ("answer", "code", "retry", "dead"),
    [
        (failure(404, "UNREGISTERED"), "UNREGISTERED", False, True),
        (failure(403, "SENDER_ID_MISMATCH"), "SENDER_ID_MISMATCH", False, True),
        ((400, {"error": {"status": "X", "details": [{"fieldViolations": [{"field": "message.token"}]}]}}),
         "UNREGISTERED", False, True),
        ((400, {"error": {"status": "INVALID_ARGUMENT"}}), "INVALID_ARGUMENT", False, False),
        (failure(429, "QUOTA_EXCEEDED"), "QUOTA_EXCEEDED", True, False),
        (failure(503, "UNAVAILABLE"), "UNAVAILABLE", True, False),
        ((500, {}), "http_500", True, False),
        (urllib.error.URLError("no route"), "no_connection", True, False),
        (TimeoutError(), "no_connection", True, False),
    ],
)  # fmt: skip
def test_what_an_error_means(google, answer, code, retry, dead):
    google.answers += [TOKEN, answer]
    result = push()
    assert (result.status, result.error, result.retry, result.dead) == ("FAILED", code, retry, dead)


def test_a_refused_account_and_a_bad_file_are_said_clearly(google, settings):
    google.answers.append((400, {"error": "invalid_grant"}))
    with pytest.raises(NotConfigured, match="refused the service account"):
        push()
    for text in ("", "{}", "not json", '{"project_id": "a", "client_email": "", "private_key": "x"}'):
        google.path.write_text(text)
        assert get_push_adapter().missing() == ["FCM_SERVICE_ACCOUNT_FILE"]
    google.path.write_text('{"project_id": "a", "client_email": "b", "private_key": "x"}')
    with pytest.raises(NotConfigured, match="private key"):
        push()
    settings.FCM_SERVICE_ACCOUNT_FILE = ""
    with pytest.raises(NotConfigured, match="set FCM_SERVICE_ACCOUNT_FILE"):
        push()
    settings.PUSH_PROVIDER = "pigeon"
    with pytest.raises(ImproperlyConfigured, match="mock, fcm"):
        get_push_adapter()


def test_nothing_secret_reaches_the_log(google, caplog):
    google.answers += [TOKEN, failure(503, "UNAVAILABLE")]
    push("secret-phone-token")
    assert "UNAVAILABLE" in caplog.text
    assert not any(x in caplog.text for x in ("secret-phone-token", "at-1", "PRIVATE KEY", "A paper"))


# ---------------------------------------------------------------- the phones
def test_dead_tokens_are_removed_and_the_living_phone_still_rings(org, google):
    person = make_person(org)
    for token in ("old", "new"):
        devices.register(person, token)
    google.answers += [TOKEN, failure(404, "UNREGISTERED"), SENT]
    went = devices.send(person.pk, "t", "b", {})
    assert (went.sent, went.phones, went.retry) == (1, 1, False)
    left = PushDevice.objects.get()
    dead = json.loads(google.seen[1].data)["message"]["token"]
    assert {left.token, dead} == {"old", "new"}


def test_a_phone_that_was_silent_for_two_months_is_no_app(org):
    person = make_person(org)
    devices.register(person, "a")
    assert devices.with_app([person]) == {person.pk}
    PushDevice.objects.update(last_seen_at=timezone.now() - timedelta(days=devices.ACTIVE_DAYS + 1))
    assert devices.with_app([person]) == set()
    devices.register(person, "a")  # it reports in again
    assert devices.with_app([person]) == {person.pk}


def test_an_app_counts_only_while_push_can_reach_it(org, settings):
    person = make_person(org)
    devices.register(person, "a")
    settings.PUSH_PROVIDER = "fcm"  # without its file
    assert not devices.with_app([person])
    settings.PUSH_PROVIDER, settings.SMS_PROVIDER = "mock", "cloudxino"  # real SMS, no real push
    assert not devices.with_app([person])


# ---------------------------------------------------------------- make push-check
def check(**options) -> str:
    out = io.StringIO()
    call_command("push_check", stdout=out, **options)
    return out.getvalue()


def test_push_check_says_what_is_missing(org, google, settings):
    person = make_person(org, mobile="01911000321")
    with pytest.raises(CommandError, match="Who gets it"):
        check()
    with pytest.raises(CommandError, match="No active person"):
        check(to="nobody")
    with pytest.raises(CommandError, match="no phone with the app"):
        check(to=person.username)
    devices.register(person, "a")
    google.answers += [TOKEN, SENT, SENT, failure(503, "UNAVAILABLE")]
    assert "1 of 1" in check(to=person.username) and "1 of 1" in check(to="01911000321")
    with pytest.raises(CommandError, match="not sent: UNAVAILABLE"):
        check(to=person.username)
    settings.FCM_SERVICE_ACCOUNT_FILE = ""
    with pytest.raises(CommandError, match="FCM_SERVICE_ACCOUNT_FILE"):
        check(to=person.username)
    settings.PUSH_PROVIDER = "mock"
    with pytest.raises(CommandError, match="PUSH_PROVIDER=mock"):
        check(to=person.username)
