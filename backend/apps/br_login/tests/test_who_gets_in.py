"""Audit of phase 12: the ways in that must stay shut, and a lock that hits one number only."""

from __future__ import annotations

import base64
import json

import pytest

from apps.br_comms.models import SmsOutbox
from apps.br_org.models import OfficeStatus
from apps.br_org.tests.test_api import error_code, get, send
from apps.br_org.tests.test_scope import holder, office
from core.accounts.models import User
from core.organizations.tests.fixtures import client_for

from .helpers import PASSWORD, A, bearer, browser, last_sms, no_wait, person, phone, post, signed_in, wrong

pytestmark = pytest.mark.django_db


def test_a_token_of_the_old_login_server_opens_nothing(org):
    user, _ = person(org)
    part = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()  # noqa: E731
    claims = {"sub": user.external_id, "preferred_username": user.username, "iss": "http://localhost/realms/br"}
    for algorithm, signature in (("RS256", "c2lnbmF0dXJl"), ("none", "")):
        token = f"{part({'alg': algorithm, 'typ': 'JWT'})}.{part(claims)}.{signature}"
        assert bearer(token).get("/api/v1/me/").status_code == 401


def test_a_code_sent_to_another_number_is_refused(org):
    (_, mine), (_, theirs) = person(org), person(org)
    victim = post(browser(), "login/", mobile=theirs, password=PASSWORD).json()["ticket"]
    their_code = last_sms()
    no_wait()
    post(browser(), "login/", mobile=mine, password=PASSWORD)
    my_code = last_sms() if last_sms() != their_code else wrong(their_code)
    thief = browser()
    assert post(thief, "code/confirm/", ticket=victim, code=my_code).status_code in (400, 401)
    assert thief.get("/api/v1/me/").status_code == 401


@pytest.mark.parametrize("flow", ["login", "FIRST_LOGIN", "RESET", "APP"])
def test_a_person_who_is_switched_off_gets_no_code_by_any_way(org, flow):
    user, number = person(org)
    User.objects.filter(pk=user.pk).update(is_active=False)
    if flow == "login":
        post(browser(), "login/", mobile=number, password=PASSWORD)
    else:
        post(browser(), "code/", mobile=number, flow=flow)
    assert not SmsOutbox.objects.exists()


def test_a_person_of_a_store_that_is_not_live_can_log_in_but_not_open_it_themselves(org):
    store = office(org, "SSAE/WAY-CML")
    store.status = OfficeStatus.PREPARING
    store.save()
    both = client_for(holder(org, "SSAE-CML", "SK-CML"), org)
    assert get(both, "/opening/SSAE/WAY-CML/").status_code == 200  # the opening stock is their first work
    ready = send(both, "post", "/offices/SSAE/WAY-CML/live/")
    assert ready.status_code == 403 and error_code(ready)  # only the Admin turns it live


def test_locking_one_number_leaves_the_rest_of_the_office_alone(org):
    (_, victim), (_, colleague) = person(org), person(org)
    already_in, app = signed_in(victim), phone(victim)
    here = "10.1.1.9"

    def login(number, password):
        return browser().post(A + "login/", {"mobile": number, "password": password}, format="json", REMOTE_ADDR=here)

    for _ in range(5):
        no_wait()
        login(victim, "wrong-password")
    no_wait()
    locked = login(victim, PASSWORD)
    assert locked.status_code >= 400
    assert login(colleague, PASSWORD).status_code == 200
    assert already_in.get("/api/v1/me/").status_code == 200  # who is inside keeps working
    assert bearer(app["access_token"]).get("/api/v1/me/").status_code == 200


@pytest.mark.setting("br.login.tries_per_address")
def test_nobody_outside_can_use_up_the_tries_of_an_office(org):
    """The address is the one our own proxy adds; what the caller writes in front of it does not count."""
    from apps.br_comms.tests.helpers import set_setting

    _, number = person(org)
    set_setting(org, "br.login.tries_per_address", 50)
    body = {"mobile": "01999999999", "password": "x"}
    for _ in range(51):
        browser().post(A + "login/", body, format="json", HTTP_X_FORWARDED_FOR="10.1.1.1, 203.0.113.7")
    outside = browser().post(A + "login/", body, format="json", HTTP_X_FORWARDED_FOR="10.1.1.1, 203.0.113.7")
    assert outside.status_code == 429
    office_net = browser().post(
        A + "login/", {"mobile": number, "password": PASSWORD}, format="json", HTTP_X_FORWARDED_FOR="10.1.1.1"
    )
    assert office_net.status_code == 200
