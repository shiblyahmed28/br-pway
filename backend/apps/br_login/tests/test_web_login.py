"""12.1: number and password, then a code; first login; forgotten password; the lock; who learns what."""

from __future__ import annotations

import logging
from io import StringIO

import pytest
from django.core.management import call_command

from apps.br_comms.models import Delivery, SmsOutbox
from apps.br_comms.tests.helpers import make_person, set_setting
from apps.br_login import services, services_guard
from apps.br_login.models import LoginAccount, LoginSession, LoginTicket, RememberedBrowser
from apps.br_org.models import Employee
from core.audit.models import AuditLog, LoginEvent

from .helpers import PASSWORD, A, bearer, browser, last_sms, later, no_wait, person, phone, post, signed_in, wrong

pytestmark = pytest.mark.django_db


def actions() -> list[str]:
    return list(AuditLog.objects.filter(action__startswith="br_login.").order_by("id").values_list("action", flat=True))


# ---------------------------------------------------------------- the later login
def test_number_and_password_then_the_code_opens_the_session(org):
    user, number = person(org)
    client = browser()
    first = post(client, "login/", mobile=number, password=PASSWORD)
    assert first.status_code == 200 and first.json()["next"] == "code" and first.json()["sent"]
    assert first.json()["masked_target"].endswith(number[-3:]) and number not in first.content.decode()
    assert client.get("/api/v1/me/").status_code == 401  # the password alone opens nothing
    assert "br_session" not in first.cookies

    done = post(client, "code/confirm/", ticket=first.json()["ticket"], code=last_sms())
    cookie = done.cookies["br_session"]
    assert done.json() == {"next": "done"} and cookie["httponly"] and cookie["samesite"] == "Lax"
    me = client.get("/api/v1/me/")
    assert me.status_code == 200 and user.username in me.content.decode()
    assert actions() == ["br_login.login"]
    assert LoginEvent.objects.get().event_type == "LOGIN"
    assert LoginSession.objects.get().token_hash != cookie.value  # only a hash is kept


@pytest.mark.parametrize("typed", ["+88{}", "88{}", "{}"])
def test_the_number_may_be_typed_with_88_or_in_bangla(org, typed):
    _, number = person(org)
    bangla = number.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
    assert post(browser(), "login/", mobile=typed.format(number), password=PASSWORD).status_code == 200
    assert post(browser(), "login/", mobile=bangla, password=PASSWORD).status_code == 200
    assert post(browser(), "login/", mobile="12345", password=PASSWORD).json()["error"]["code"] == "validation_error"


def test_a_wrong_password_sends_no_sms(org):
    _, number = person(org)
    res = post(browser(), "login/", mobile=number, password="not-this-one")
    assert res.status_code == 400 and res.json()["error"]["code"] == "login_invalid"
    assert not SmsOutbox.objects.exists() and not LoginTicket.objects.exists()
    assert actions() == ["br_login.failed"]
    assert LoginEvent.objects.get().event_type == "LOGIN_ERROR"


def test_a_ticket_opens_nothing_and_works_once(org):
    _, number = person(org)
    client = browser()
    ticket = post(client, "login/", mobile=number, password=PASSWORD).json()["ticket"]
    assert bearer(ticket).get("/api/v1/me/").status_code == 401
    code = last_sms()
    assert post(client, "code/confirm/", ticket=ticket, code=code).status_code == 200
    again = post(browser(), "code/confirm/", ticket=ticket, code=code)
    assert again.status_code == 400 and again.json()["error"]["code"] == "login_restart"
    assert post(browser(), "password/", ticket=ticket, new_password="another-good-1").status_code == 400


def test_wrong_and_expired_codes(org):
    _, number = person(org)
    ticket = post(browser(), "login/", mobile=number, password=PASSWORD).json()["ticket"]
    code = last_sms()
    assert post(browser(), "code/confirm/", ticket=ticket, code=wrong(code)).json()["error"]["code"] == "code_invalid"
    later(minutes=6)
    assert post(browser(), "code/confirm/", ticket=ticket, code=code).json()["error"]["code"] == "code_expired"
    later(minutes=5)
    assert post(browser(), "code/confirm/", ticket=ticket, code=code).json()["error"]["code"] == "login_restart"


def test_a_new_code_after_60_seconds_replaces_the_old_one(org):
    _, number = person(org)
    ticket = post(browser(), "login/", mobile=number, password=PASSWORD).json()["ticket"]
    old = last_sms()
    soon = post(browser(), "code/resend/", ticket=ticket)
    assert soon.status_code == 429 and 1 <= int(soon.json()["error"]["details"][0]["message"]) <= 60
    no_wait()
    assert post(browser(), "code/resend/", ticket=ticket).json()["sent"]
    new = last_sms()
    if old != new:
        assert post(browser(), "code/confirm/", ticket=ticket, code=old).status_code == 400
    assert post(browser(), "code/confirm/", ticket=ticket, code=new).status_code == 200


def test_a_code_of_one_login_is_no_good_for_another_kind(org):
    _, number = person(org)
    login = post(browser(), "login/", mobile=number, password=PASSWORD).json()["ticket"]
    login_code = last_sms()
    no_wait()
    reset = post(browser(), "code/", mobile=number, flow="RESET").json()["ticket"]
    reset_code = last_sms()
    if login_code != reset_code:
        assert post(browser(), "code/confirm/", ticket=reset, code=login_code).status_code == 400
        assert post(browser(), "code/confirm/", ticket=login, code=reset_code).status_code == 400
    # nor does the code service of the stock out know it
    from apps.br_comms.models import OtpChallenge

    assert not OtpChallenge.objects.exists()


# ---------------------------------------------------------------- first login, forgotten password
def test_the_first_login_sets_a_password_and_signs_in(org):
    _, number = person(org, password="")
    assert post(browser(), "login/", mobile=number, password=PASSWORD).json()["error"]["code"] == "login_invalid"
    client = browser()
    ticket = post(client, "code/", mobile=number, flow="FIRST_LOGIN").json()["ticket"]
    skipped = post(client, "password/", ticket=ticket, new_password=PASSWORD)
    assert skipped.json()["error"]["code"] == "login_restart"  # the code cannot be left out
    step = post(client, "code/confirm/", ticket=ticket, code=last_sms())
    assert step.json()["next"] == "password" and client.get("/api/v1/me/").status_code == 401
    for bad, why in ((number, "own_number"), ("short", "too_short"), ("password123", "too_common")):
        res = post(client, "password/", ticket=step.json()["ticket"], new_password=bad)
        assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == why
    done = post(client, "password/", ticket=step.json()["ticket"], new_password=PASSWORD)
    assert done.json() == {"next": "done"} and client.get("/api/v1/me/").status_code == 200
    assert actions()[-2:] == ["br_login.password_set", "br_login.login"]
    assert not Delivery.objects.filter(event_code="br.login.password_changed").exists()
    signed_in(number)


def test_a_forgotten_password_ends_every_other_login_and_tells_the_person(org):
    set_setting(org, "br.login.web_otp", "new_browser")
    user, number = person(org)
    old = signed_in(number, remember=True)
    app = phone(number)
    assert RememberedBrowser.objects.filter(ended_at__isnull=True).count() == 1

    client = browser()
    no_wait()
    ticket = post(client, "code/", mobile=number, flow="RESET").json()["ticket"]
    ticket = post(client, "code/confirm/", ticket=ticket, code=last_sms()).json()["ticket"]
    assert post(client, "password/", ticket=ticket, new_password="new-rail-2026").json() == {"next": "done"}

    assert client.get("/api/v1/me/").status_code == 200
    assert old.get("/api/v1/me/").status_code == 401
    assert bearer(app["access_token"]).get("/api/v1/me/").status_code == 401
    assert post(browser(), "refresh/", refresh_token=app["refresh_token"], device_id="phone-1").status_code == 401
    assert not RememberedBrowser.objects.filter(ended_at__isnull=True).exists()
    no_wait()
    assert post(old, "login/", mobile=number, password=PASSWORD).status_code == 400  # the old password
    assert post(old, "login/", mobile=number, password="new-rail-2026").json()["next"] == "code"
    assert "br_login.password_reset" in actions()
    assert Delivery.objects.filter(event_code="br.login.password_changed", recipient=user).exists()


def test_changing_the_password_keeps_this_login_only(org):
    _, number = person(org)
    here, other = signed_in(number), signed_in(number)
    token = {"HTTP_X_CSRFTOKEN": here.cookies["csrftoken"].value}

    def change(**body):
        return here.post(A + "password/change/", body, format="json", **token)

    assert change(current_password="wrong-one", new_password="new-rail-2026").status_code == 400
    assert change(current_password=PASSWORD, new_password="short").status_code == 400
    assert change(current_password=PASSWORD, new_password="new-rail-2026").status_code == 204
    assert here.get("/api/v1/me/").status_code == 200 and other.get("/api/v1/me/").status_code == 401
    assert "br_login.password_changed" in actions()


def test_an_admin_needs_twelve_characters_and_always_the_code(org):
    set_setting(org, "br.login.web_otp", "new_browser")
    user, number = person(org, password="")
    user.is_super_admin = True
    user.save()
    ticket = post(browser(), "code/", mobile=number, flow="FIRST_LOGIN").json()["ticket"]
    ticket = post(browser(), "code/confirm/", ticket=ticket, code=last_sms()).json()["ticket"]
    assert post(browser(), "password/", ticket=ticket, new_password="rail-7-slee").status_code == 400
    assert post(browser(), "password/", ticket=ticket, new_password="rail-7-sleeper").status_code == 200
    client = signed_in(number, remember=True)
    assert "br_browser" not in client.cookies
    no_wait()
    assert post(client, "login/", mobile=number, password="rail-7-sleeper").json()["next"] == "code"


# ---------------------------------------------------------------- when the website asks for the code
@pytest.mark.setting("br.login.web_otp")
def test_the_setting_decides_when_the_website_asks_for_the_code(org):
    _, number = person(org)
    _, other = person(org)
    client = signed_in(number, remember=True)
    assert "br_browser" not in client.cookies  # every login: nothing is remembered
    no_wait()
    assert post(client, "login/", mobile=number, password=PASSWORD).json()["next"] == "code"

    set_setting(org, "br.login.web_otp", "new_browser")
    assert "br_browser" not in signed_in(number).cookies  # not ticked
    client = signed_in(number, remember=True)
    assert client.cookies["br_browser"]["httponly"]
    before = SmsOutbox.objects.count()
    assert post(client, "login/", mobile=number, password=PASSWORD).json() == {"next": "done"}
    assert post(client, "login/", mobile=number, password="not-this-one").status_code == 400
    assert SmsOutbox.objects.count() == before
    assert post(client, "login/", mobile=other, password=PASSWORD).json()["next"] == "code"  # bound to the person
    no_wait()
    assert post(browser(), "login/", mobile=number, password=PASSWORD).json()["next"] == "code"  # another browser

    set_setting(org, "br.login.web_otp", "every_login")
    no_wait()
    assert post(client, "login/", mobile=number, password=PASSWORD).json()["next"] == "code"


@pytest.mark.setting("br.login.browser_days")
def test_a_known_browser_needs_a_code_again_after_the_days_of_the_setting(org):
    from datetime import timedelta

    from django.utils import timezone

    set_setting(org, "br.login.web_otp", "new_browser")
    _, number = person(org)
    client = signed_in(number, remember=True)
    RememberedBrowser.objects.update(remembered_at=timezone.now() - timedelta(days=10))
    assert post(client, "login/", mobile=number, password=PASSWORD).json()["next"] == "done"
    set_setting(org, "br.login.browser_days", 7)
    no_wait()
    assert post(client, "login/", mobile=number, password=PASSWORD).json()["next"] == "code"


# ---------------------------------------------------------------- the lock (CO-212)
def test_five_wrong_tries_lock_for_15_minutes_and_a_new_code_does_not_reset_the_count(org):
    _, number = person(org)
    for _ in range(2):
        post(browser(), "login/", mobile=number, password="not-this-one")
    ticket = post(browser(), "login/", mobile=number, password=PASSWORD).json()["ticket"]
    code = last_sms()
    for _ in range(2):
        assert post(browser(), "code/confirm/", ticket=ticket, code=wrong(code)).status_code == 400
    no_wait()
    post(browser(), "code/resend/", ticket=ticket)
    code = last_sms()
    fifth = post(browser(), "code/confirm/", ticket=ticket, code=wrong(code))
    assert fifth.status_code == 429 and fifth.json()["error"]["code"] == "login_locked"
    assert post(browser(), "code/confirm/", ticket=ticket, code=code).json()["error"]["code"] == "login_locked"
    assert post(browser(), "login/", mobile=number, password=PASSWORD).json()["error"]["code"] == "login_locked"
    assert actions().count("br_login.locked") == 1
    later(minutes=14)
    assert post(browser(), "login/", mobile=number, password=PASSWORD).status_code == 429
    later(minutes=1, seconds=1)
    signed_in(number)
    for _ in range(4):  # the count began again
        assert post(browser(), "login/", mobile=number, password="not-this-one").status_code == 400


def test_a_right_password_does_not_wipe_out_wrong_codes(org):
    _, number = person(org)
    for _ in range(4):
        no_wait()
        ticket = post(browser(), "login/", mobile=number, password=PASSWORD).json()["ticket"]
        post(browser(), "code/confirm/", ticket=ticket, code=wrong(last_sms()))
    no_wait()
    ticket = post(browser(), "login/", mobile=number, password=PASSWORD).json()["ticket"]
    assert post(browser(), "code/confirm/", ticket=ticket, code=wrong(last_sms())).status_code == 429


def test_a_lock_leaves_an_open_session_alone(org):
    _, number = person(org)
    client = signed_in(number)
    for _ in range(5):
        post(browser(), "login/", mobile=number, password="not-this-one")
    assert client.get("/api/v1/me/").status_code == 200


# ---------------------------------------------------------------- nobody learns whether a number exists
@pytest.mark.parametrize("kind", ["unknown", "inactive user", "inactive staff"])
def test_the_answers_are_the_same_for_every_number(org, kind, monkeypatch):
    from django.utils import timezone

    from apps.br_org.models import Employee

    stopped = timezone.now()
    monkeypatch.setattr(timezone, "now", lambda: stopped)  # the answers hold the seconds left of a wait
    _, known = person(org)
    user, number = person(org)
    if kind == "unknown":
        number = "01999999999"
    elif kind == "inactive user":
        user.is_active = False
        user.save()
    else:
        Employee.objects.filter(user=user).update(is_active=False)

    def trail(mobile):
        out = []
        for path, body in (
            ("login/", {"password": "not-this-one"}),
            ("code/", {"flow": "RESET"}),
            ("code/", {"flow": "FIRST_LOGIN"}),
            ("code/", {"flow": "APP"}),
        ):
            res = post(browser(), path, mobile=mobile, **body)
            data = res.json()
            ticket = data.pop("ticket", "")
            data.pop("masked_target", None)
            data.get("error", {}).pop("request_id", None)
            out.append((res.status_code, data))
            if ticket:
                bad = post(browser(), "code/confirm/", ticket=ticket, code="12345x", device_id="d")
                out.append((bad.status_code, bad.json()["error"]["code"]))
        out += [post(browser(), "login/", mobile=mobile, password="not-this-one").status_code for _ in range(2)]
        return out

    assert trail(number) == trail(known)
    before = SmsOutbox.objects.count()
    no_wait()
    post(browser(), "code/", mobile=number, flow="RESET")
    assert SmsOutbox.objects.count() == before  # nothing goes to a stranger or a person who left


def test_an_unknown_number_costs_one_password_comparison_too(org, monkeypatch):
    from apps.br_login import services_password

    calls = []
    real = services_password.check_password

    def counted(password, encoded):
        calls.append(1)
        return real(password, encoded)

    monkeypatch.setattr(services_password, "check_password", counted)
    _, number = person(org)
    _, new = person(org, password="")
    for mobile in (number, new, "01999999999"):
        post(browser(), "login/", mobile=mobile, password="not-this-one")
    assert len(calls) == 3


# ---------------------------------------------------------------- limits (CO-213)
@pytest.mark.setting("br.login.tries_per_address")
def test_fifty_people_of_one_office_can_log_in_and_misuse_is_stopped(org):
    people = [person(org)[1] for _ in range(50)]
    for number in people:
        res = browser().post(
            A + "login/", {"mobile": number, "password": PASSWORD}, format="json", REMOTE_ADDR="10.1.1.1"
        )
        assert res.status_code == 200 and res.json()["sent"]
    set_setting(org, "br.login.tries_per_address", 50)
    res = browser().post(
        A + "login/", {"mobile": people[0], "password": PASSWORD}, format="json", REMOTE_ADDR="10.1.1.1"
    )
    assert res.status_code == 429 and res.json()["error"]["code"] == "login_too_many"
    elsewhere = browser().post(A + "code/", {"mobile": people[0], "flow": "APP"}, format="json", REMOTE_ADDR="10.1.1.2")
    assert elsewhere.status_code == 200


@pytest.mark.setting("br.login.codes_per_number")
def test_a_number_gets_only_so_many_codes(org):
    from django.core.cache import cache

    set_setting(org, "br.login.codes_per_number", 2)
    _, number = person(org)
    key = services_guard.digest(number)

    def ask():
        cache.delete(f"br-login:wait:{key}")
        return post(browser(), "code/", mobile=number, flow="APP").status_code

    assert [ask(), ask(), ask()] == [200, 200, 429]
    set_setting(org, "br.login.codes_per_number", 5)
    assert ask() == 200


# ---------------------------------------------------------------- SMS down, fixed code, logs
def test_when_sms_is_down_the_code_can_go_by_email(org, monkeypatch, mailoutbox):
    from apps.br_comms import services as comms
    from apps.br_comms.adapters import NotConfigured

    def down(*args, **kwargs):
        raise NotConfigured("down")

    monkeypatch.setattr(comms, "send_sms", down)
    _, number = person(org, email="rafiq@example.test")
    first = post(browser(), "login/", mobile=number, password=PASSWORD).json()
    assert first["next"] == "code" and not first["sent"] and first["resend_after"] == 0
    by_mail = post(browser(), "code/resend/", ticket=first["ticket"], channel="email").json()
    assert by_mail["sent"] and by_mail["masked_target"] == "r***@example.test"
    from apps.br_comms.tests.helpers import last_code

    assert post(browser(), "code/confirm/", ticket=first["ticket"], code=last_code()).status_code == 200


@pytest.mark.setting("br.otp.channel")
def test_codes_go_by_sms_unless_the_setting_says_email(org, settings, mailoutbox):
    from apps.br_comms import otp
    from core.settings_registry import registry

    assert registry.definition("br.otp.channel").default == "sms"
    assert otp.channel_mode() == "email"  # no provider yet and nobody chose: codes must reach people (D-BR-124)
    settings.SMS_PROVIDER = "cloudxino"
    assert otp.channel_mode() == "sms"
    settings.SMS_PROVIDER = "mock"
    _, number = person(org, email="rafiq@example.test")  # chooses SMS
    post(browser(), "login/", mobile=number, password=PASSWORD)
    assert SmsOutbox.objects.count() == 1 and not mailoutbox
    set_setting(org, "br.otp.channel", "email")
    no_wait()
    res = post(browser(), "login/", mobile=number, password=PASSWORD).json()
    assert len(mailoutbox) == 1 and res["masked_target"] == "r***@example.test"


@pytest.mark.parametrize(("debug", "demo", "works"), [(True, True, True), (True, False, False), (False, True, False)])
def test_the_fixed_code_needs_debug_and_demo_mode(org, settings, debug, demo, works):
    settings.OTP_FIXED_CODE, settings.DEBUG, settings.BR_DEMO_MODE = "246810", debug, demo
    assert (services._new_code() == "246810") is works


def test_no_password_code_or_token_is_logged(org, caplog):
    caplog.set_level(logging.DEBUG)
    _, number = person(org)
    secret = "very-secret-rail-9"
    post(browser(), "login/", mobile=number, password=secret)
    client = browser()
    ticket = post(client, "login/", mobile=number, password=PASSWORD).json()["ticket"]
    code = last_sms()
    post(client, "code/confirm/", ticket=ticket, code=code)
    app = phone(number)
    renewed = post(browser(), "refresh/", refresh_token=app["refresh_token"], device_id="phone-1").json()
    no_wait()
    reset = post(browser(), "code/", mobile=number, flow="RESET").json()["ticket"]
    reset = post(browser(), "code/confirm/", ticket=reset, code=last_sms()).json()["ticket"]
    post(browser(), "password/", ticket=reset, new_password="new-rail-2026")
    secrets = [
        secret, PASSWORD, "new-rail-2026", code, ticket, reset, client.cookies["br_session"].value,
        app["access_token"], app["refresh_token"], renewed["access_token"], renewed["refresh_token"],
    ]  # fmt: skip
    # the SQL log of DEBUG holds the mock SMS on purpose: it is off outside development
    logged = " ".join(f"{r.getMessage()} {r.__dict__}" for r in caplog.records if r.name != "django.db.backends")
    audited = " ".join(str(row) for row in AuditLog.objects.values_list("changes", "object_repr"))
    assert logged and not [s for s in secrets if s in logged or s in audited]
    assert not LoginAccount.objects.filter(password_hash__contains=PASSWORD).exists()


# ---------------------------------------------------------------- for the page and the Admin
def test_the_answer_says_whether_this_person_may_be_remembered(org):
    """The page offers "Remember this computer" only where it counts: never for the Admin."""
    set_setting(org, "br.login.web_otp", "new_browser")
    _, number = person(org)
    assert post(browser(), "login/", mobile=number, password=PASSWORD).json()["can_remember"] is True
    boss, number = person(org)
    boss.is_super_admin = True
    boss.save()
    assert "can_remember" not in post(browser(), "login/", mobile=number, password=PASSWORD).json()


def test_the_list_of_people_who_cannot_log_in(org):
    good, _ = person(org)
    missing = make_person(org, mobile="", username="aa-missing")
    invalid = make_person(org, mobile="+8801730900001", username="aa-invalid")  # not the stored form
    first, second = (make_person(org, mobile="", username=f"aa-twice{n}") for n in (1, 2))
    LoginAccount.objects.create(user=first, mobile="01730900002")
    Employee.objects.filter(user=invalid).update(is_active=True)
    make_person(org, mobile="01730900002", username="aa-twice3")
    out = StringIO()
    call_command("list_login_numbers", stdout=out)
    lines = dict(line.split("\t", 1) for line in out.getvalue().splitlines() if "\t" in line)
    assert lines[missing.username].endswith("missing") and lines[invalid.username].endswith("not valid")
    assert lines[first.username].endswith("used twice") and lines["aa-twice3"].endswith("used twice")
    assert lines[second.username].endswith("missing") and good.username not in lines
