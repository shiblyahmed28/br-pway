"""12.1: how long a session lives, CSRF, the phone's tokens, the list of devices, the command, production settings."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest
from django.contrib.auth.hashers import identify_hasher, make_password
from django.core.management import CommandError, call_command
from django.test import override_settings

from apps.br_comms.tests.helpers import set_setting
from apps.br_login import services
from apps.br_login.models import LoginGuard, LoginSession, LoginTicket, RefreshToken
from core.accounts.models import User
from core.audit.models import ApiSession, AuditLog
from core.audit.services import sessions as core_sessions

from .helpers import PASSWORD, A, bearer, browser, last_sms, later, person, phone, post, signed_in

pytestmark = pytest.mark.django_db


# ---------------------------------------------------------------- website
def test_the_session_ends_after_30_minutes_without_use(org):
    _, number = person(org)
    client = signed_in(number)
    later(minutes=29)
    assert client.get("/api/v1/me/").status_code == 200  # used: the 30 minutes begin again
    later(minutes=29)
    assert client.get("/api/v1/me/", HTTP_X_BACKGROUND="1").status_code == 200  # the page itself asked
    later(minutes=2)
    res = client.get("/api/v1/me/")
    assert res.status_code == 401 and res.json()["error"]["code"] == "session_ended"
    assert LoginSession.objects.get().end_reason == "IDLE"


def test_a_change_needs_the_csrf_token_and_our_own_page(org):
    _, number = person(org)
    client = signed_in(number, client=browser(enforce_csrf_checks=True))
    token = client.cookies["csrftoken"].value
    assert client.get("/api/v1/me/").status_code == 200
    refused = client.post(A + "logout/")
    assert refused.status_code == 403 and refused.json()["error"]["code"] == "csrf_failed"
    foreign = client.post(A + "logout/", HTTP_X_CSRFTOKEN=token, HTTP_ORIGIN="https://evil.example")
    assert foreign.status_code == 403
    assert client.post(A + "logout/", HTTP_X_CSRFTOKEN=token).status_code == 204
    assert client.get("/api/v1/me/").status_code == 401


def test_a_form_of_another_website_cannot_log_somebody_in(org):
    _, number = person(org)
    res = browser().post(A + "login/", {"mobile": number, "password": PASSWORD})  # multipart, as a form sends it
    assert res.status_code == 415


@override_settings(SESSION_COOKIE_SECURE=True)
def test_the_cookie_is_secure_in_production(org):
    _, number = person(org)
    assert signed_in(number).cookies["br_session"]["secure"]


def test_logging_out_ends_the_session_for_a_copied_cookie_too(org):
    _, number = person(org)
    client = signed_in(number)
    copied = browser()
    copied.cookies["br_session"] = client.cookies["br_session"].value
    assert copied.get("/api/v1/me/").status_code == 200
    client.post(A + "logout/")
    assert copied.get("/api/v1/me/").status_code == 401


def test_a_person_who_is_switched_off_is_out_at_once(org):
    user, number = person(org)
    client, app = signed_in(number), phone(number)
    User.objects.filter(pk=user.pk).update(is_active=False)
    assert client.get("/api/v1/me/").status_code == 401
    assert bearer(app["access_token"]).get("/api/v1/me/").status_code == 401
    assert post(browser(), "refresh/", refresh_token=app["refresh_token"], device_id="phone-1").status_code == 401


def test_sign_out_everywhere_of_the_admin_page_ends_both_kinds(org):
    user, number = person(org)
    boss = User.objects.create(keycloak_sub="sub-boss-x", username="boss-x", is_super_admin=True)
    client, app = signed_in(number), phone(number)
    assert ApiSession.objects.filter(user=user).count() == 2
    core_sessions.force_logout_user(boss, org, user)
    assert client.get("/api/v1/me/").status_code == 401
    assert bearer(app["access_token"]).get("/api/v1/me/").status_code == 401
    assert post(browser(), "refresh/", refresh_token=app["refresh_token"], device_id="phone-1").status_code == 401


# ---------------------------------------------------------------- phone
def test_the_phone_gets_new_tokens_and_the_old_ones_stop(org):
    _, number = person(org)
    first = phone(number)
    assert bearer(first["access_token"]).get("/api/v1/me/").status_code == 200 and first["expires_in"] == 600
    later(minutes=11)
    old = bearer(first["access_token"]).get("/api/v1/me/")
    assert old.status_code == 401 and old.json()["error"]["code"] == "token_expired"
    second = post(browser(), "refresh/", refresh_token=first["refresh_token"], device_id="phone-1").json()
    assert second["refresh_token"] != first["refresh_token"]
    assert bearer(second["access_token"]).get("/api/v1/me/").status_code == 200


def test_an_old_refresh_token_ends_the_login_of_the_phone(org):
    _, number = person(org)
    other = phone(number, "phone-2")
    first = phone(number)
    second = post(browser(), "refresh/", refresh_token=first["refresh_token"], device_id="phone-1").json()
    stolen = post(browser(), "refresh/", refresh_token=first["refresh_token"], device_id="phone-1")
    assert stolen.status_code == 401 and stolen.json()["error"]["code"] == "session_ended"
    assert bearer(second["access_token"]).get("/api/v1/me/").status_code == 401
    assert post(browser(), "refresh/", refresh_token=second["refresh_token"], device_id="phone-1").status_code == 401
    assert AuditLog.objects.filter(action="br_login.session_ended", changes__reason="STOLEN").count() == 1
    assert bearer(other["access_token"]).get("/api/v1/me/").status_code == 200  # only that phone


def test_a_refresh_token_works_only_on_its_own_phone(org):
    _, number = person(org)
    tokens = phone(number)
    assert post(browser(), "refresh/", refresh_token=tokens["refresh_token"], device_id="thief").status_code == 401
    assert LoginSession.objects.get().end_reason == "STOLEN"
    assert post(browser(), "refresh/", refresh_token="nonsense", device_id="phone-1").status_code == 401


@pytest.mark.setting("br.login.phone_days")
def test_the_phone_needs_a_code_again_after_the_days_of_the_setting(org):
    _, number = person(org)
    tokens = phone(number)
    later(days=20)
    tokens = post(browser(), "refresh/", refresh_token=tokens["refresh_token"], device_id="phone-1").json()
    assert "access_token" in tokens
    set_setting(org, "br.login.phone_days", 14)
    assert post(browser(), "refresh/", refresh_token=tokens["refresh_token"], device_id="phone-1").status_code == 401


def test_the_app_must_name_its_phone_and_holds_one_login_per_phone(org):
    _, number = person(org)
    ticket = post(browser(), "code/", mobile=number, flow="APP").json()["ticket"]
    assert post(browser(), "code/confirm/", ticket=ticket, code=last_sms()).status_code == 400
    first, _second = phone(number), phone(number)
    assert LoginSession.objects.filter(ended_at__isnull=True).count() == 1
    assert bearer(first["access_token"]).get("/api/v1/me/").status_code == 401


# ---------------------------------------------------------------- my devices
def test_a_person_sees_and_ends_only_their_own_devices(org):
    _, number = person(org)
    _, stranger = person(org)
    client = signed_in(number)
    tokens = phone(number)
    signed_in(stranger)
    rows = client.get(A + "devices/").json()
    assert sorted((r["kind"], r["current"]) for r in rows) == [("APP", False), ("WEB", True)]
    mine = next(r for r in rows if r["kind"] == "APP")
    assert mine["name"] == "Nokia G21"
    other = LoginSession.objects.exclude(pk__in=[r["id"] for r in rows]).get()
    assert client.delete(f"{A}devices/{other.pk}/").status_code == 404
    assert client.delete(f"{A}devices/{mine['id']}/").status_code == 204
    assert bearer(tokens["access_token"]).get("/api/v1/me/").status_code == 401
    assert len(client.get(A + "devices/").json()) == 1
    assert AuditLog.objects.filter(action="br_login.session_ended", changes__reason="DEVICE_ENDED").exists()
    assert browser().get(A + "devices/").status_code == 401


# ---------------------------------------------------------------- the first Admin, clean-up, settings
def test_the_command_reads_the_password_from_the_prompt(org, monkeypatch, capsys):
    from apps.br_login.management.commands import set_login_password as command

    admin = User.objects.create(keycloak_sub="sub-first", username="first.admin", is_super_admin=True)
    _, taken = person(org)
    typed = ["rail-7-sleeper", "rail-7-sleeper"]
    monkeypatch.setattr(command, "getpass", lambda prompt: typed[0 if "New" in prompt else 1])

    def run(**kwargs):
        call_command("set_login_password", username="first.admin", **kwargs)

    with pytest.raises(CommandError, match="no mobile number"):
        run()
    with pytest.raises(CommandError, match="Another person"):
        run(mobile=taken)
    run(mobile="01811111111")
    assert "rail-7-sleeper" not in capsys.readouterr().out
    typed[1] = "different"
    with pytest.raises(CommandError, match="differ"):
        run()
    typed[:] = ["short-one-1", "short-one-1"]  # 11 characters: too short for the Admin
    with pytest.raises(CommandError, match="12"):
        run()
    set_setting(org, "br.otp.channel", "sms")
    client = signed_in("01811111111", password="rail-7-sleeper")
    assert client.get("/api/v1/me/").json()["username"] == admin.username


def test_old_rows_are_cleaned_up(org):
    _, number = person(org)
    phone(number)
    post(browser(), "login/", mobile=number, password="not-this-one")
    assert services.purge() == 0
    later(days=2)
    assert services.purge() == 2 and not LoginTicket.objects.exists() and not LoginGuard.objects.exists()
    assert RefreshToken.objects.count() == 1  # the phone is still signed in


def test_passwords_are_hashed_with_argon2():
    from config.settings import base

    with override_settings(PASSWORD_HASHERS=base.PASSWORD_HASHERS):
        assert identify_hasher(make_password("x")).algorithm == "argon2"


@pytest.mark.parametrize(("fixed", "starts"), [("246810", False), ("", True)])
def test_production_refuses_to_start_with_a_fixed_code(fixed, starts):
    env = {
        **os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.prod", "DJANGO_DEBUG": "false",
        "OTP_FIXED_CODE": fixed,
        "DJANGO_SECRET_KEY": "x" * 50, "FIELD_ENCRYPTION_KEY": "x", "ALLOWED_HOSTS": "example.test",
        "KEYCLOAK_ADMIN_ADAPTER": "http", "BR_DEMO_MODE": "false",
    }  # fmt: skip
    done = subprocess.run(
        [sys.executable, "-c", "import config.settings.prod"], env=env, capture_output=True, text=True, timeout=60
    )
    assert (done.returncode == 0) is starts, done.stderr[-400:]
    assert starts or "OTP_FIXED_CODE" in done.stderr
