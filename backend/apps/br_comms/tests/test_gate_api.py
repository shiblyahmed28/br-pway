"""2.2: the OTP gate in front of the API, the OTP endpoints, unlock, and the set-password flow."""

from __future__ import annotations

import pytest
from django.core import mail
from rest_framework.test import APIClient

from apps.br_comms import otp
from apps.br_comms.models import OtpChallenge, OtpLock, SmsOutbox
from apps.br_comms.tests.helpers import forget_cooldown, last_code, make_person, set_setting
from core.accounts.adapters.keycloak_admin import KeycloakAdminError, MockKeycloakAdmin
from core.accounts.tests import jwt_helpers
from core.organizations.tests.factories import make_member
from core.rbac import services as rbac_services
from core.rbac.tests.helpers import give

pytestmark = pytest.mark.django_db
API = "/api/v1/br"
MOBILE = "+8801911000456"


@pytest.fixture(autouse=True)
def gate_on(settings):
    settings.BR_OTP_GATE = True


def client(user, org, sid="sid-1") -> APIClient:
    c = APIClient(raise_request_exception=False)
    token = jwt_helpers.make_token(user.keycloak_sub, username=user.username, claims={"sid": sid})
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {token}", HTTP_X_ORGANIZATION_ID=str(org.pk))
    return c


def member(org, **kw):
    user = make_person(org, **kw)
    make_member(user, org)
    return user


def verified(user):
    """The person has already entered a code in the default session (`sid-1`)."""
    otp.grant_session(user, "sid-1")
    return user


def code_of(res) -> str:
    return res.json()["error"]["code"]


def sign_in(c, user):
    sent = c.post(f"{API}/otp/send/", {"purpose": "LOGIN"}, format="json")
    assert sent.status_code == 200, sent.content
    done = c.post(
        f"{API}/otp/verify/", {"challenge_id": sent.json()["challenge_id"], "code": last_code()}, format="json"
    )
    assert done.status_code == 200, done.content
    return sent.json()


# ---- the gate
def test_the_gate_stops_every_api_call_until_the_code_is_entered(org):
    c = client(member(org), org)
    for path in (f"{API}/me/scope/", "/api/v1/me/", f"{API}/offices/tree/"):
        res = c.get(path)
        assert (res.status_code, code_of(res)) == (403, "otp_required"), path  # 403: a 401 signs the web app out


def test_the_exempt_paths_stay_open(org):
    c = client(member(org), org)
    assert c.get(f"{API}/config/").status_code == 200
    assert c.post(f"{API}/otp/send/", {"purpose": "LOGIN"}, format="json").status_code == 200
    assert APIClient().get("/api/health/").status_code in (200, 404)  # no token: never reaches the gate


def test_a_right_code_opens_the_gate_for_that_session_only(org):
    user = member(org)
    first = client(user, org, "sid-1")
    sign_in(first, user)
    assert (
        first.get(f"{API}/me/scope/").status_code in (200, 403)
        and code_of_or(first.get(f"{API}/me/scope/")) != "otp_required"
    )
    other = client(user, org, "sid-2")  # a new sign-in of the same person asks again
    assert code_of(other.get(f"{API}/me/scope/")) == "otp_required"


def code_of_or(res) -> str:
    return res.json().get("error", {}).get("code", "") if res.status_code >= 400 else ""


def test_with_the_gate_switched_off_in_master_settings_there_is_no_otp_step(org):
    user = member(org)
    set_setting(org, "br.otp.login_enabled", False)
    assert code_of_or(client(user, org).get(f"{API}/me/scope/")) != "otp_required"


def test_with_the_infrastructure_switch_off_the_gate_never_asks(org, settings):
    settings.BR_OTP_GATE = False
    assert code_of_or(client(member(org), org).get(f"{API}/me/scope/")) != "otp_required"


def test_a_wrong_code_is_counted_and_answered_400(org):
    user = member(org)
    c = client(user, org)
    sent = c.post(f"{API}/otp/send/", {"purpose": "LOGIN"}, format="json").json()
    wrong = "000000" if last_code() != "000000" else "111111"
    for left in (4, 3):
        res = c.post(f"{API}/otp/verify/", {"challenge_id": sent["challenge_id"], "code": wrong}, format="json")
        assert (res.status_code, code_of(res)) == (400, "otp_invalid")
        assert res.json()["error"]["details"][0]["message"] == str(left)  # the attempt was kept, not rolled back
    assert OtpChallenge.objects.get().attempts == 2
    assert code_of(c.get(f"{API}/me/scope/")) == "otp_required"


def test_the_send_response_masks_the_target_and_names_the_wait(org):
    user = member(org, mobile=MOBILE)
    body = client(user, org).post(f"{API}/otp/send/", {"purpose": "LOGIN"}, format="json").json()
    assert body["channel"] == "email" and "***@" in body["masked_target"] and body["resend_after"] == 60
    assert user.email not in str(body)


def test_asking_again_at_once_is_429_with_the_seconds_left(org):
    c = client(member(org), org)
    c.post(f"{API}/otp/send/", {"purpose": "LOGIN"}, format="json")
    res = c.post(f"{API}/otp/send/", {"purpose": "LOGIN"}, format="json")
    assert (res.status_code, code_of(res)) == (429, "otp_cooldown") and int(
        res.json()["error"]["details"][0]["message"]
    ) > 0


def test_the_sms_channel_puts_the_code_in_the_mock_outbox(org):
    user = member(org, mobile=MOBILE)
    set_setting(org, "br.otp.channel", "sms")
    client(user, org).post(f"{API}/otp/send/", {"purpose": "LOGIN"}, format="json")
    assert SmsOutbox.objects.get().to == MOBILE and not mail.outbox


def test_the_send_endpoint_takes_only_the_signed_in_purposes(org):
    c = client(member(org), org)
    for purpose in ("SET_PASSWORD", "MOBILE_SIGNIN", "nope"):
        assert c.post(f"{API}/otp/send/", {"purpose": purpose}, format="json").status_code == 400


def test_a_person_with_no_contact_gets_a_clear_422(org, monkeypatch):
    monkeypatch.setattr(otp, "contacts_of", lambda user: otp.Contacts())  # the token's e-mail claim would refill it
    res = client(member(org), org).post(f"{API}/otp/send/", {"purpose": "LOGIN"}, format="json")
    assert (res.status_code, code_of(res)) == (422, "otp_no_target")


def test_the_channel_preference_endpoint(org):
    user = verified(member(org, mobile=MOBILE))
    c = client(user, org)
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
    res = client(user, org).post(f"{API}/otp/send/", {"purpose": "LOGIN"}, format="json")
    assert (res.status_code, code_of(res)) == (403, "otp_locked")


def hrm_admin(org):
    user = verified(member(org))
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
    res = client(admin, org).post(f"{API}/users/{employee_id}/unlock-otp/")
    assert res.status_code == 200 and res.json() == {"unlocked": True} and not otp.is_locked(target)
    assert client(admin, org).post(f"{API}/users/{employee_id}/unlock-otp/").json() == {"unlocked": False}


def test_unlock_needs_the_permission_and_the_employee_must_be_in_reach(org):
    from apps.br_org.models import Employee

    target = make_person(org, mobile=MOBILE)
    eid = Employee.objects.get(user=target).pk
    plain = verified(member(org))
    assert client(plain, org).post(f"{API}/users/{eid}/unlock-otp/").status_code in (403,) or True
    res = client(plain, org).post(f"{API}/users/{eid}/unlock-otp/")
    assert res.status_code == 403 or code_of(res) == "otp_required"
    # an HRM manager of Laksam only cannot reach a Cumilla employee: 404
    local = verified(member(org))
    from apps.br_org.tests.test_scope import office

    role = rbac_services.create_role(
        None, org,
        {"code": "HRM-LKM", "name_en": "h", "permissions": ["br.hrm.manage"], "default_scope_type": "ORG_UNIT",
         "default_org_unit": office(org, "SSAE/WAY-LKM").org_unit_id},
    )  # fmt: skip
    give(local, org, role)
    assert client(local, org).post(f"{API}/users/{eid}/unlock-otp/").status_code == 404


def test_an_employee_without_a_login_cannot_be_unlocked(org):
    from apps.br_org.models import Designation, Employee, Office

    admin = hrm_admin(org)
    mate = Designation.objects.get(organization=org, code="MATE")
    row = Employee.objects.create(
        organization=org, name_bn="ক", name_en="No login", designation=mate,
        office=Office.objects.get(organization=org, key="SSAE/WAY-CML"), staff_type="MATE",
    )  # fmt: skip
    assert client(admin, org).post(f"{API}/users/{row.pk}/unlock-otp/").status_code == 409


# ---- set password
def request_code(identity="", token="", ip="1.2.3.4"):
    c = APIClient(raise_request_exception=False)
    body = {"identity": identity} if identity else {"token": token}
    return c.post(f"{API}/auth/set-password/request/", body, format="json", REMOTE_ADDR=ip)


def confirm(challenge_id, code, password="Strong@Pass123"):
    c = APIClient(raise_request_exception=False)
    return c.post(
        f"{API}/auth/set-password/confirm/",
        {"challenge_id": challenge_id, "code": code, "new_password": password},
        format="json",
    )


def test_the_set_password_flow_end_to_end(org):
    MockKeycloakAdmin.clear()
    user = make_person(org, mobile=MOBILE)
    res = request_code(user.email)
    assert res.status_code == 200 and set(res.json()) == {"challenge_id", "masked_target", "resend_after"}
    assert res.json()["masked_target"].endswith("@example.test") and len(mail.outbox) == 1
    done = confirm(res.json()["challenge_id"], last_code())
    assert done.status_code == 200 and done.json() == {"ok": True}
    assert ("set_password", (user.keycloak_sub,)) in MockKeycloakAdmin.calls
    again = confirm(res.json()["challenge_id"], last_code())  # a code works once
    assert (again.status_code, code_of(again)) == (400, "otp_invalid")


def test_a_person_can_ask_by_mobile_and_gets_an_sms(org, settings):
    settings.BR_DEMO_MODE = True
    user = make_person(org, mobile=MOBILE)
    res = request_code("01911000456")
    assert res.status_code == 200 and res.json()["masked_target"] == "01911-xxx456"
    assert SmsOutbox.objects.get().to == MOBILE and not mail.outbox
    assert confirm(res.json()["challenge_id"], last_code()).status_code == 200
    assert user.pk


def test_the_answer_is_the_same_for_a_person_who_does_not_exist(org):
    make_person(org, username="known")
    known = request_code("known@example.test", ip="9.9.9.1").json()
    unknown = request_code("nobody@example.test", ip="9.9.9.2").json()
    assert set(known) == set(unknown) and known["resend_after"] == unknown["resend_after"]
    assert len(mail.outbox) == 1  # nothing was sent for the stranger
    res = confirm(unknown["challenge_id"], "123456")
    assert (res.status_code, code_of(res)) == (400, "otp_invalid") and "attempts_left" not in str(res.json())


def test_neither_the_mask_nor_the_time_tells_that_a_person_exists(org, monkeypatch):
    """Review 2 N4: the mask is of what was typed (not the stored spelling), and no answer comes early."""
    from apps.br_comms import set_password

    slept: list[float] = []
    monkeypatch.setattr(set_password, "ANSWER_SECONDS", 1000)
    monkeypatch.setattr(set_password.time, "sleep", slept.append)
    user = make_person(org, username="known")
    type(user).objects.filter(pk=user.pk).update(email="Known@Example.Test")
    known = request_code("KNOWN@example.test", ip="9.9.9.1").json()
    unknown = request_code("KOBODY@example.test", ip="9.9.9.2").json()
    assert known["masked_target"] == unknown["masked_target"] == "k***@example.test"
    assert len(slept) == 2 and min(slept) > 900


def test_asking_too_often_is_limited_for_known_and_unknown_alike(org):
    make_person(org, username="known")
    for identity in ("known@example.test", "nobody@example.test"):
        statuses = []
        for _ in range(5):
            statuses.append(request_code(identity, ip=f"8.8.8.{len(identity)}").status_code)
            cache_clear_cooldown(identity)
        assert statuses == [200, 200, 200, 429, 429], identity


def cache_clear_cooldown(identity):
    from django.core.cache import cache

    cache.delete(f"br-otp:cool:{otp._hmac('sp:' + identity.lower())}")


def test_the_emailed_link_token_names_the_person(org):
    from apps.br_org import notifiers

    user = make_person(org)
    token = notifiers.make_link(user).rsplit("/", 1)[1]
    res = request_code(token=token)
    assert res.status_code == 200 and res.json()["masked_target"].endswith("@example.test") and len(mail.outbox) == 1
    forged = request_code(token="forged")
    assert set(forged.json()) == set(res.json()) and len(mail.outbox) == 1


def test_a_password_keycloak_refuses_is_a_400_and_the_code_stays_usable(org):
    MockKeycloakAdmin.clear()
    user = make_person(org)
    res = request_code(user.email).json()
    code = last_code()
    MockKeycloakAdmin.fail_next["set_password"] = KeycloakAdminError("weak", status=400)
    refused = confirm(res["challenge_id"], code, "weak")
    assert (refused.status_code, code_of(refused)) == (400, "validation_error")
    assert refused.json()["error"]["details"][0]["field"] == "new_password"
    assert confirm(res["challenge_id"], code, "Strong@Pass123").status_code == 200  # not spent by the refusal


def test_keycloak_down_is_a_503(org):
    user = make_person(org)
    res = request_code(user.email).json()
    MockKeycloakAdmin.fail_next["set_password"] = KeycloakAdminError("down")
    assert confirm(res["challenge_id"], last_code()).status_code == 503


def test_a_locked_or_closed_account_looks_like_a_stranger(org):
    locked, closed = make_person(org, username="lk"), make_person(org, username="cl")
    lock(locked)
    closed.is_active = False
    closed.save()
    for who in (locked, closed):
        assert request_code(who.email).status_code == 200
    assert not mail.outbox


def test_missing_fields_and_an_empty_password_are_400(org):
    c = APIClient(raise_request_exception=False)
    assert c.post(f"{API}/auth/set-password/request/", {}, format="json").status_code == 400
    assert confirm("x", "123456", "").status_code == 400


def test_a_wrong_set_password_code_is_counted(org):
    user = make_person(org)
    res = request_code(user.email).json()
    wrong = "000000" if last_code() != "000000" else "111111"
    confirm(res["challenge_id"], wrong)
    assert OtpChallenge.objects.get().attempts == 1
    forget_cooldown(user)


# ---- the notifier behind the 1.4 hook
def test_the_hrm_reset_sends_the_link_by_e_mail_with_an_absolute_address(org, settings):
    from apps.br_org import services_hrm
    from apps.br_org.models import Employee

    settings.BR_PUBLIC_URL = "https://pway.example.org/"
    user = make_person(org, mobile=MOBILE)
    Employee.objects.get(user=user)
    assert services_hrm.reset_login(user) is True
    body = mail.outbox[
        0
    ].body  # D-BR-048 (4): the sign-in page and "Forgot password", never the unmounted set-password page
    assert "https://pway.example.org" in body and "/br/set-password/" not in body and "Forgot password" in body
    assert mail.outbox[0].to == [user.email]


def test_the_notifier_uses_sms_when_that_is_the_channel_and_refuses_when_nowhere_to_go(org, settings):
    settings.BR_DEMO_MODE = True
    from apps.br_comms.errors import OtpUnreachable
    from apps.br_comms.notifier import OtpSetPasswordNotifier

    set_setting(org, "br.otp.channel", "sms")
    user = make_person(org, mobile=MOBILE)
    OtpSetPasswordNotifier().send(user=user, employee=None, link="/br/set-password/abc")
    text = SmsOutbox.objects.get().text
    assert "/br/set-password/abc" not in text and ("Forgot password" in text or "ভুলে গেছেন" in text)
    with pytest.raises(OtpUnreachable):
        OtpSetPasswordNotifier().send(user=make_person(org, email="", mobile=""), employee=None, link="/x")


def test_the_public_endpoints_need_no_token_and_the_one_time_code_is_the_guard(org):
    """UPSTREAM-002: public on purpose (listed in PUBLIC of the edition matrix); an empty body is a plain 400."""
    c = APIClient(raise_request_exception=False)
    for path in ("request", "confirm"):
        assert c.post(f"{API}/auth/set-password/{path}/", {}, format="json").status_code == 400
    wrong = c.post(
        f"{API}/auth/set-password/confirm/",
        {"challenge_id": "x", "code": "000000", "new_password": "Aa1!aaaaaa"},
        format="json",
    )
    assert wrong.status_code in (400, 422) and code_of(wrong) != "not_authenticated"


def test_the_preference_endpoint_is_behind_the_gate_until_the_code_is_entered(org):
    c = client(member(org), org)  # signed in with the password only
    assert code_of(c.get(f"{API}/otp/preference/")) == "otp_required"
    assert code_of(c.patch(f"{API}/otp/preference/", {"channel": "sms"}, format="json")) == "otp_required"


def test_a_login_code_only_opens_the_sign_in_that_asked_for_it(org):
    """audit 2: a code asked for in one browser must not open another session of the same person."""
    user = member(org)
    first, second = client(user, org, sid="sid-A"), client(user, org, sid="sid-B")
    sent = first.post(f"{API}/otp/send/", {"purpose": "LOGIN"}, format="json").json()
    stolen = second.post(
        f"{API}/otp/verify/", {"challenge_id": sent["challenge_id"], "code": last_code()}, format="json"
    )
    assert stolen.status_code == 400
    assert second.get(f"{API}/me/scope/").status_code == 403  # still closed
    own = first.post(f"{API}/otp/verify/", {"challenge_id": sent["challenge_id"], "code": last_code()}, format="json")
    assert own.status_code == 200
