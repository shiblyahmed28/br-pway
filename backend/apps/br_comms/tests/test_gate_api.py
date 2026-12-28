"""2.2: the code endpoints, unlock, and the message about a login."""

from __future__ import annotations

import pytest
from django.core import mail

from apps.br_comms import otp
from apps.br_comms.models import OtpChallenge, OtpLock, SmsOutbox
from apps.br_comms.tests.helpers import last_code, make_person, set_setting
from core.organizations.tests.factories import make_member
from core.organizations.tests.fixtures import client_for
from core.rbac import services as rbac_services
from core.rbac.tests.helpers import give

pytestmark = pytest.mark.django_db
API = "/api/v1/br"
MOBILE = "01911000456"


def member(org, **kw):
    user = make_person(org, **kw)
    make_member(user, org)
    return user


def code_of(res) -> str:
    return res.json()["error"]["code"]


def test_a_wrong_code_is_counted_and_answered_400(org):
    user = member(org)
    c = client_for(user, org)
    sent = c.post(f"{API}/otp/send/", {"purpose": "DIRECT_OUT"}, format="json").json()
    wrong = "000000" if last_code() != "000000" else "111111"
    for left in (4, 3):
        res = c.post(f"{API}/otp/verify/", {"challenge_id": sent["challenge_id"], "code": wrong}, format="json")
        assert (res.status_code, code_of(res)) == (400, "otp_invalid")
        assert res.json()["error"]["details"][0]["message"] == str(left)  # the attempt was kept, not rolled back
    assert OtpChallenge.objects.get().attempts == 2


def test_the_send_response_masks_the_target_and_names_the_wait(org):
    user = member(org, mobile=MOBILE)
    body = client_for(user, org).post(f"{API}/otp/send/", {"purpose": "DIRECT_OUT"}, format="json").json()
    assert body["channel"] == "email" and "***@" in body["masked_target"] and body["resend_after"] == 60
    assert user.email not in str(body)


def test_asking_again_at_once_is_429_with_the_seconds_left(org):
    c = client_for(member(org), org)
    c.post(f"{API}/otp/send/", {"purpose": "DIRECT_OUT"}, format="json")
    res = c.post(f"{API}/otp/send/", {"purpose": "DIRECT_OUT"}, format="json")
    assert (res.status_code, code_of(res)) == (429, "otp_cooldown") and int(
        res.json()["error"]["details"][0]["message"]
    ) > 0


def test_the_sms_channel_puts_the_code_in_the_mock_outbox(org):
    user = member(org, mobile=MOBILE)
    set_setting(org, "br.otp.channel", "sms")
    client_for(user, org).post(f"{API}/otp/send/", {"purpose": "DIRECT_OUT"}, format="json")
    assert SmsOutbox.objects.get().to == "+88" + MOBILE and not mail.outbox


def test_the_send_endpoint_takes_only_the_signed_in_purposes(org):
    c = client_for(member(org), org)
    for purpose in ("LOGIN", "SET_PASSWORD", "MOBILE_SIGNIN", "nope"):
        assert c.post(f"{API}/otp/send/", {"purpose": purpose}, format="json").status_code == 400


def test_a_person_with_no_contact_gets_a_clear_422(org, monkeypatch):
    monkeypatch.setattr(otp, "contacts_of", lambda user: otp.Contacts())
    res = client_for(member(org), org).post(f"{API}/otp/send/", {"purpose": "DIRECT_OUT"}, format="json")
    assert (res.status_code, code_of(res)) == (422, "otp_no_target")


def test_the_channel_preference_endpoint(org):
    user = member(org, mobile=MOBILE)
    c = client_for(user, org)
    body = c.get(f"{API}/otp/preference/").json()
    assert (body["mode"], body["can_choose"], body["channel"], body["has_mobile"]) == ("email", False, "email", True)
    set_setting(org, "br.otp.channel", "user_choice")
    assert c.patch(f"{API}/otp/preference/", {"channel": "sms"}, format="json").json()["channel"] == "sms"
    assert c.patch(f"{API}/otp/preference/", {"channel": "pigeon"}, format="json").status_code == 400


# ---- lock and unlock
def lock(user):
    OtpLock.objects.create(user=user, locked_at=otp.timezone.now())


def test_a_locked_account_is_told_so(org):
    user = member(org)
    lock(user)
    res = client_for(user, org).post(f"{API}/otp/send/", {"purpose": "DIRECT_OUT"}, format="json")
    assert (res.status_code, code_of(res)) == (403, "otp_locked")


def hrm_admin(org):
    user = member(org)
    role = rbac_services.create_role(
        None,
        org,
        {"code": "HRM-ADM", "name_en": "h", "permissions": ["br.hrm.manage"], "default_scope_type": "ORGANIZATION"},
    )
    give(user, org, role)
    return user


def test_an_hrm_manager_unlocks_an_account_in_reach(org):
    target = make_person(org, mobile=MOBILE)
    lock(target)
    admin = hrm_admin(org)
    employee_id = (
        target.__class__.objects.get(pk=target.pk).pk
        and __import__("apps.br_org.models", fromlist=["Employee"]).Employee.objects.get(user=target).pk
    )
    res = client_for(admin, org).post(f"{API}/users/{employee_id}/unlock-otp/")
    assert res.status_code == 200 and res.json() == {"unlocked": True} and not otp.is_locked(target)
    assert client_for(admin, org).post(f"{API}/users/{employee_id}/unlock-otp/").json() == {"unlocked": False}


def test_unlock_needs_the_permission_and_the_employee_must_be_in_reach(org):
    from apps.br_org.models import Employee

    target = make_person(org, mobile=MOBILE)
    eid = Employee.objects.get(user=target).pk
    plain = member(org)
    res = client_for(plain, org).post(f"{API}/users/{eid}/unlock-otp/")
    assert res.status_code == 403
    # an HRM manager of Laksam only cannot reach a Cumilla employee: 404
    local = member(org)
    from apps.br_org.tests.test_scope import office

    role = rbac_services.create_role(
        None, org,
        {"code": "HRM-LKM", "name_en": "h", "permissions": ["br.hrm.manage"], "default_scope_type": "ORG_UNIT",
         "default_org_unit": office(org, "SSAE/WAY-LKM").org_unit_id},
    )  # fmt: skip
    give(local, org, role)
    assert client_for(local, org).post(f"{API}/users/{eid}/unlock-otp/").status_code == 404


def test_an_employee_without_a_login_cannot_be_unlocked(org):
    from apps.br_org.models import Designation, Employee, Office

    admin = hrm_admin(org)
    mate = Designation.objects.get(organization=org, code="MATE")
    row = Employee.objects.create(
        organization=org, name_bn="ক", name_en="No login", designation=mate,
        office=Office.objects.get(organization=org, key="SSAE/WAY-CML"), staff_type="MATE",
    )  # fmt: skip
    assert client_for(admin, org).post(f"{API}/users/{row.pk}/unlock-otp/").status_code == 409


# ---- the notifier behind the 1.4 hook
def test_the_hrm_reset_sends_the_link_by_e_mail_with_an_absolute_address(org, settings):
    from apps.br_org import services_hrm
    from apps.br_org.models import Employee

    settings.BR_PUBLIC_URL = "https://pway.example.org/"
    user = make_person(org, mobile=MOBILE)
    Employee.objects.get(user=user)
    assert services_hrm.reset_login(user) is True
    body = mail.outbox[0].body
    assert "https://pway.example.org/login/forgot" in body
    assert mail.outbox[0].to == [user.email]


def test_the_notifier_uses_sms_when_that_is_the_channel_and_refuses_when_nowhere_to_go(org, settings):
    settings.BR_DEMO_MODE = True
    from apps.br_comms.errors import OtpUnreachable
    from apps.br_comms.notifier import MessageLoginNotifier

    set_setting(org, "br.otp.channel", "sms")
    user = make_person(org, mobile=MOBILE)
    MessageLoginNotifier().send(user=user, employee=None, link="/login/first")
    text = SmsOutbox.objects.get().text
    assert text.endswith("/login/first")
    with pytest.raises(OtpUnreachable):
        MessageLoginNotifier().send(user=make_person(org, email="", mobile=""), employee=None, link="/x")
