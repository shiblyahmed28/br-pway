"""2.3: the notification endpoints: matrix, wording, delivery log with scope, resend, and the inbox/bell."""

from __future__ import annotations

import pytest

from apps.br_comms.models import Delivery, DeliveryStatus, MatrixCell, NotifyTemplate
from apps.br_comms.notify.services import emit
from apps.br_org.models import Office
from core.accounts.models import User
from core.organizations.tests.factories import make_member
from core.organizations.tests.fixtures import client_for
from core.rbac import services as rbac_services
from core.rbac.tests.helpers import give

pytestmark = pytest.mark.django_db
API = "/api/v1/br/notify"


def office(org, key="SSAE/WAY-CML") -> Office:
    return Office.objects.get(organization=org, key=key)


def holder(org, permissions, *, code="NOTIFY-T", unit_office: Office | None = None, name="notify-user") -> User:
    user = User.objects.create(external_id=f"sub-{name}", username=name)
    make_member(user, org)
    spec = {"code": code, "name_en": "t", "permissions": permissions}
    if unit_office is None:
        spec["default_scope_type"] = "ORGANIZATION"
    else:
        spec.update(default_scope_type="ORG_UNIT", default_org_unit=unit_office.org_unit_id)
    give(user, org, rbac_services.create_role(None, org, spec))
    return user


@pytest.fixture
def manager(org):
    return holder(org, ["br.notify.manage", "br.notify.log"], name="notify-mgr")


def as_user(org, user):
    return client_for(user, org)


# ---------------------------------------------------------------- matrix
def test_matrix_lists_every_event_with_its_rows_and_switches(org, manager):
    res = as_user(org, manager).get(f"{API}/matrix/")
    assert res.status_code == 200
    body = res.json()
    assert body["channels"] == ["IN_APP", "EMAIL", "SMS", "PUSH"]
    assert body["state"] == {
        "sms": {"provider": "mock", "missing": [], "used_today": 0, "daily_limit": 1000},
        "push": {"provider": "mock", "missing": [], "phones": 0},
    }
    ready = next(e for e in body["events"] if e["code"] == "br.req.ready")
    assert ready["rows"] == [
        {"recipient_kind": "REQUESTER", "channels": {"IN_APP": True, "EMAIL": False, "SMS": True, "PUSH": True}}
    ]
    assert {e["module"] for e in body["events"]} >= {"br_org", "br_store", "br_reports"}


def test_the_admin_page_names_the_keys_that_are_missing(org, manager, settings):
    settings.SMS_PROVIDER, settings.PUSH_PROVIDER, settings.SMS_API_SECRET = "cloudxino", "fcm", ""
    state = as_user(org, manager).get(f"{API}/matrix/").json()["state"]
    assert (state["sms"]["provider"], state["sms"]["missing"]) == ("cloudxino", ["SMS_API_KEY", "SMS_API_SECRET"])
    assert (state["push"]["provider"], state["push"]["missing"]) == ("fcm", ["FCM_SERVICE_ACCOUNT_FILE"])


def test_matrix_put_switches_cells_and_returns_the_new_state(org, manager):
    cell = {"event_code": "br.req.ready", "recipient_kind": "REQUESTER", "channel": "EMAIL", "enabled": True}
    res = as_user(org, manager).put(
        f"{API}/matrix/", {"cells": [cell, {**cell, "channel": "SMS", "enabled": False}]}, format="json"
    )
    assert res.status_code == 200
    row = next(e for e in res.json()["events"] if e["code"] == "br.req.ready")["rows"][0]["channels"]
    assert (row["EMAIL"], row["SMS"]) == (True, False)
    assert MatrixCell.objects.get(event_code="br.req.ready", recipient_kind="REQUESTER", channel="EMAIL").enabled


@pytest.mark.parametrize(
    "cell",
    [
        {"event_code": "br.nope", "recipient_kind": "ADMIN", "channel": "SMS", "enabled": True},
        {"event_code": "br.req.ready", "recipient_kind": "ADMIN", "channel": "SMS", "enabled": True},
        {"event_code": "br.req.ready", "recipient_kind": "REQUESTER", "channel": "FAX", "enabled": True},
    ],
)
def test_matrix_put_refuses_unknown_cells(org, manager, cell):
    res = as_user(org, manager).put(f"{API}/matrix/", {"cells": [cell]}, format="json")
    assert res.status_code == 400
    assert not MatrixCell.objects.filter(channel="FAX").exists()


def test_matrix_and_wording_need_the_manage_permission(org):
    viewer = holder(org, ["br.notify.log"], code="LOG-ONLY", name="log-only")
    c = as_user(org, viewer)
    assert c.get(f"{API}/matrix/").status_code == 403
    assert c.put(f"{API}/matrix/", {"cells": []}, format="json").status_code == 403
    assert c.get(f"{API}/templates/").status_code == 403
    assert c.post(f"{API}/templates/preview/", {}, format="json").status_code == 403


# ---------------------------------------------------------------- wording
def test_templates_list_shows_the_default_then_the_admins_own(org, manager):
    c = as_user(org, manager)
    rows = c.get(f"{API}/templates/").json()["results"]
    row = next(r for r in rows if (r["event_code"], r["channel"], r["lang"]) == ("br.req.ready", "SMS", "bn"))
    assert row["source"] == "default" and "{{ ref }}" in row["body"] and "office_name" in row["variables"]
    saved = c.put(
        f"{API}/templates/",
        {"event_code": "br.req.ready", "channel": "SMS", "lang": "bn", "body": "প্রস্তুত {{ ref }}"},
        format="json",
    )
    assert saved.status_code == 200 and saved.json()["version"] == 1
    rows = c.get(f"{API}/templates/").json()["results"]
    row = next(r for r in rows if (r["event_code"], r["channel"], r["lang"]) == ("br.req.ready", "SMS", "bn"))
    assert (row["source"], row["body"]) == ("custom", "প্রস্তুত {{ ref }}")
    gone = c.delete(f"{API}/templates/?event_code=br.req.ready&channel=SMS&lang=bn")
    assert gone.status_code == 204 and not NotifyTemplate.objects.exists()
    assert c.delete(f"{API}/templates/?event_code=br.req.ready&channel=SMS&lang=bn").status_code == 404
    assert c.delete(f"{API}/templates/?event_code=br.req.ready").status_code == 400


def test_a_wording_with_an_error_is_a_400_with_the_field(org, manager):
    res = as_user(org, manager).put(
        f"{API}/templates/",
        {"event_code": "br.req.ready", "channel": "SMS", "lang": "bn", "body": "{% load x %}"},
        format="json",
    )
    assert res.status_code == 400
    assert res.json()["error"]["details"][0]["field"] == "body"


def test_preview_renders_with_sample_values(org, manager):
    res = as_user(org, manager).post(
        f"{API}/templates/preview/",
        {"event_code": "br.req.ready", "channel": "SMS", "body": "{{ ref }} @ {{ office_name }}"},
        format="json",
    )
    assert res.status_code == 200
    assert res.json() == {
        "subject": "",
        "body": "000123 @ SSAE/WAY-Cumilla",
        "encoding": "GSM7",
        "length": 25,
        "parts": 1,
    }


# ---------------------------------------------------------------- delivery log
def make_log(org):
    emit("br.opening.locked", office=office(org))  # CML: ssae, sk, aen, saen
    emit("br.opening.locked", office=office(org, "SSAE/WAY-CTG"))
    emit("br.map.edited", actor=User.objects.get(username="br.admin"))  # no office


def test_the_log_is_filtered_and_paged(org, manager):
    make_log(org)
    c = as_user(org, manager)
    body = c.get(f"{API}/deliveries/").json()
    assert body["count"] == Delivery.objects.count() and body["results"][0]["event_code"]
    one = c.get(f"{API}/deliveries/?event=br.map.edited").json()
    assert {r["event_code"] for r in one["results"]} == {"br.map.edited"}
    cml = c.get(f"{API}/deliveries/?event=br.opening.locked&office=SSAE/WAY-CML&channel=IN_APP").json()
    assert cml["count"] == 4 and {r["office_key"] for r in cml["results"]} == {"SSAE/WAY-CML"}
    assert c.get(f"{API}/deliveries/?event=br.opening.locked&q=ssae.cml").json()["count"] == 1
    assert c.get(f"{API}/deliveries/?status=FAILED").json()["count"] == 0
    assert c.get(f"{API}/deliveries/?from=2000-01-01&to=2999-01-01").json()["count"] == body["count"]
    assert c.get(f"{API}/deliveries/?from=yesterday").status_code == 400


def test_a_log_reader_sees_only_their_own_offices(org):
    make_log(org)
    reader = holder(org, ["br.notify.log"], code="LOG-CML", unit_office=office(org, "SSAE/WAY-CML"), name="log-cml")
    body = as_user(org, reader).get(f"{API}/deliveries/?event=br.opening.locked").json()
    assert body["count"] == 4
    assert {r["office_key"] for r in body["results"]} == {"SSAE/WAY-CML"}  # not CTG
    everything = as_user(org, reader).get(f"{API}/deliveries/").json()
    assert None not in {r["office_key"] for r in everything["results"]}  # nor the office-less admin events


def test_resend_is_for_failed_messages_in_reach(org, manager):
    emit("br.opening.locked", office=office(org))
    row = Delivery.objects.filter(event_code="br.opening.locked").first()
    assert row is not None
    Delivery.objects.filter(pk=row.pk).update(
        channel="EMAIL", status=DeliveryStatus.FAILED, attempts=3, address="a@example.test"
    )
    c = as_user(org, manager)
    res = c.post(f"{API}/deliveries/{row.pk}/resend/")
    assert res.status_code == 200 and res.json()["status"] in ("PENDING", "SENT")
    assert c.post(f"{API}/deliveries/{row.pk}/resend/").status_code == 400  # no longer failed
    other = Delivery.objects.exclude(pk=row.pk).filter(office__key="SSAE/WAY-CML").first()
    assert other is not None
    Delivery.objects.filter(pk=other.pk).update(channel="EMAIL", status=DeliveryStatus.FAILED, address="b@example.test")
    narrow = holder(org, ["br.notify.manage"], code="MGR-CTG", unit_office=office(org, "SSAE/WAY-CTG"), name="mgr-ctg")
    assert as_user(org, narrow).post(f"{API}/deliveries/{other.pk}/resend/").status_code == 404  # out of reach: 404


# ---------------------------------------------------------------- inbox and bell
def test_the_bell_counts_my_unread_messages_only(org):
    emit("br.opening.locked", office=office(org))
    ssae, sk = User.objects.get(username="ssae.cml"), User.objects.get(username="sk.cml")
    c = as_user(org, ssae)
    assert c.get(f"{API}/inbox/unread-count/").json() == {"unread": 1}
    inbox = c.get(f"{API}/inbox/").json()
    assert inbox["count"] == 1
    item = inbox["results"][0]
    assert item["event_code"] == "br.opening.locked" and item["read_at"] is None and item["subject"]
    assert as_user(org, sk).post(f"{API}/inbox/{item['id']}/read/").status_code == 404  # someone else's message
    assert c.post(f"{API}/inbox/{item['id']}/read/").json()["read_at"] is not None
    assert c.get(f"{API}/inbox/unread-count/").json() == {"unread": 0}
    assert c.get(f"{API}/inbox/?unread=1").json()["count"] == 0
    assert c.get(f"{API}/inbox/").json()["count"] == 1
    assert as_user(org, sk).get(f"{API}/inbox/unread-count/").json() == {"unread": 1}


def test_read_all_marks_everything_of_mine(org):
    emit("br.opening.locked", office=office(org))
    emit("br.opening.locked", office=office(org))
    c = as_user(org, User.objects.get(username="ssae.cml"))
    assert c.get(f"{API}/inbox/unread-count/").json() == {"unread": 2}
    assert c.post(f"{API}/inbox/read-all/").json() == {"marked": 2}
    assert c.get(f"{API}/inbox/unread-count/").json() == {"unread": 0}


def test_the_inbox_holds_in_app_messages_only(org, manager):
    emit("br.opening.locked", office=office(org))
    sk = User.objects.get(username="sk.cml")
    Delivery.objects.filter(recipient=sk).update(channel="EMAIL")
    assert as_user(org, sk).get(f"{API}/inbox/").json()["count"] == 0


def test_a_stranger_has_no_inbox(client):
    for path in ("inbox/", "inbox/unread-count/", "matrix/", "deliveries/"):
        assert client.get(f"{API}/{path}").status_code == 401


def test_my_messages_hold_every_channel_of_mine_and_nobody_elses(org, manager):
    """D-BR-061: the user-menu page lists all channels (not only in-app), own rows only."""
    emit("br.opening.locked", office=office(org))
    sk, ssae = User.objects.get(username="sk.cml"), User.objects.get(username="ssae.cml")
    Delivery.objects.filter(recipient=sk).update(channel="EMAIL")
    mine = as_user(org, sk).get(f"{API}/mine/").json()
    assert mine["count"] >= 1 and {r["channel"] for r in mine["results"]} == {"EMAIL"}
    assert all({"status", "subject", "body", "sent_at"} <= set(r) for r in mine["results"])
    other = as_user(org, ssae).get(f"{API}/mine/").json()
    assert {r["id"] for r in other["results"]}.isdisjoint({r["id"] for r in mine["results"]})


def test_a_matrix_row_can_be_added_for_a_post_the_templates_know(org, manager):
    """2.4 / D-BR-062: the post list for the picker, then the row appears once its cells are saved."""
    c = as_user(org, manager)
    posts = {p["post"] for p in c.get(f"{API}/posts/").json()}
    assert {"SSAE", "SK", "AEN"} <= posts
    code = "br.opening.locked"
    cells = [
        {"event_code": code, "recipient_kind": "OFFICE_POST:AEN", "channel": ch, "enabled": False}
        for ch in ("IN_APP", "EMAIL", "SMS")
    ]
    assert c.put(f"{API}/matrix/", {"cells": cells}, format="json").status_code == 200
    event = next(e for e in c.get(f"{API}/matrix/").json()["events"] if e["code"] == code)
    assert "OFFICE_POST:AEN" in [r["recipient_kind"] for r in event["rows"]]


def test_the_inbox_speaks_the_language_of_the_screen(org):
    emit("br.opening.locked", office=office(org))
    ssae = User.objects.get(username="ssae.cml")
    c = as_user(org, ssae)
    row = Delivery.objects.get(recipient=ssae, channel="IN_APP", event_code="br.opening.locked")
    assert row.subject and row.subject_alt and row.subject != row.subject_alt  # both languages are kept
    by_header = {lang: c.get(f"{API}/inbox/", HTTP_ACCEPT_LANGUAGE=lang).json()["results"][0] for lang in ("bn", "en")}
    assert by_header["bn"]["subject"] != by_header["en"]["subject"]
    assert {by_header["bn"]["subject"], by_header["en"]["subject"]} == {row.subject, row.subject_alt}
    assert row.subject == by_header[row.lang]["subject"] and row.body == by_header[row.lang]["body"]
    # an older row, made before the other language was kept, still shows what it has in either language
    Delivery.objects.filter(pk=row.pk).update(subject_alt="", body_alt="")
    for lang in ("bn", "en"):
        assert c.get(f"{API}/inbox/", HTTP_ACCEPT_LANGUAGE=lang).json()["results"][0]["subject"] == row.subject
    # marking it read answers in the language of the screen too
    Delivery.objects.filter(pk=row.pk).update(subject_alt="other")
    other = "en" if row.lang == "bn" else "bn"
    assert c.post(f"{API}/inbox/{row.pk}/read/", HTTP_ACCEPT_LANGUAGE=other).json()["subject"] == "other"
