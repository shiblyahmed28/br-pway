"""2.1: GET /br/dev/sms-outbox/: demo mode or `br.notify.log`, newest first, not office data."""

import pytest

from apps.br_comms import services
from apps.br_org.tests.test_scope import person
from core.organizations.tests.factories import make_member
from core.organizations.tests.fixtures import client_for
from core.rbac import services as rbac_services
from core.rbac.tests.helpers import give

pytestmark = pytest.mark.django_db
URL = "/api/v1/br/dev/sms-outbox/"


def member(org, *codes: str):
    user = person(f"m{len(codes)}{id(codes)}")
    if codes:
        role = rbac_services.create_role(
            None, org, {"code": f"R{abs(id(codes)) % 10**6}", "name_en": "r", "permissions": list(codes),
                        "default_scope_type": "ORGANIZATION"},
        )  # fmt: skip
        give(user, org, role)
    else:
        make_member(user, org)
    return client_for(user, org)


def test_a_member_without_the_permission_is_refused_outside_demo_mode(org):
    services.send_sms("01730000228", "code 123456")
    assert member(org).get(URL).status_code == 403
    assert member(org, "br.org.view").get(URL).status_code == 403


def test_the_log_permission_opens_the_page(org):
    services.send_sms("01730000228", "আপনার কোড ১২৩৪৫৬")
    services.send_sms("01730000999", "second")
    res = member(org, "br.notify.log").get(URL)
    body = res.json()
    assert res.status_code == 200 and body["count"] == 2
    assert [r["text"] for r in body["results"]] == ["second", "আপনার কোড ১২৩৪৫৬"]  # newest first
    first = body["results"][1]
    assert (first["to"], first["status"], first["encoding"], first["parts"]) == ("+8801730000228", "MOCKED", "UCS2", 1)


def test_demo_mode_opens_it_to_every_member(org, settings):
    settings.BR_DEMO_MODE = True
    services.send_sms("01730000228", "demo")
    assert member(org).get(URL).json()["count"] == 1


def test_the_number_filter(org):
    services.send_sms("01730000228", "a")
    services.send_sms("01730000999", "b")
    client = member(org, "br.notify.log")
    assert [r["text"] for r in client.get(URL, {"to": "000999"}).json()["results"]] == ["b"]
    assert [r["text"] for r in client.get(URL, {"to": "+88017300002"}).json()["results"]] == ["a"]
    assert client.get(URL, {"to": "777"}).json()["count"] == 0


def test_a_stranger_and_an_anonymous_caller_are_refused(org, settings):
    from rest_framework.test import APIClient

    settings.BR_DEMO_MODE = True
    assert APIClient().get(URL).status_code in (401, 403)
    assert client_for(person("outsider"), org).get(URL).status_code == 403  # not a member of the organization


def test_a_log_holder_with_only_an_office_scope_is_refused_outside_demo_mode(org):
    services.send_sms("01730000228", "code 123456")
    user = person("scoped-log")
    role = rbac_services.create_role(
        None, org,
        {"code": "SCOPEDLOG", "name_en": "r", "permissions": ["br.notify.log"], "default_scope_type": "WAREHOUSES"},
    )  # fmt: skip
    give(user, org, role)
    assert client_for(user, org).get(URL).status_code == 403  # the outbox shows every office's messages
