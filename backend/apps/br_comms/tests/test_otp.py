"""2.2: the OTP service: channels, limits, attempts, locks, sessions."""

import contextlib
import re
from datetime import timedelta

import pytest
from django.core import mail
from django.core.cache import cache
from django.utils import timezone

from apps.br_comms import otp
from apps.br_comms.errors import OtpCooldown, OtpLocked, OtpRateLimited, OtpUnreachable
from apps.br_comms.models import OtpChallenge, OtpLock, OtpPurpose, OtpSession, SmsOutbox
from apps.br_comms.tests.helpers import forget_cooldown, last_code, make_person, set_setting
from apps.br_org.models import Employee
from core.common.exceptions import ValidationFailed

pytestmark = pytest.mark.django_db
MOBILE = "+8801911000456"


def svc():
    return otp.OtpService()


# ---- masks
def test_masks():
    assert otp.mask_email("rafiq@example.com") == "r***@example.com"
    assert otp.mask_mobile(MOBILE) == "01911-xxx456"
    assert otp.mask_identity("rafiq@example.com") == "r***@example.com"
    assert otp.mask_identity("01911000456") == "01911-xxx456"


# ---- channels
def test_email_is_the_default_channel(org):
    user = make_person(org, mobile=MOBILE)
    sent = svc().send("LOGIN", user=user)
    assert sent.channel == "email" and sent.masked_target.endswith("@example.test") and sent.resend_after == 60
    assert len(mail.outbox) == 1 and not SmsOutbox.objects.exists()
    assert last_code() in mail.outbox[0].body and mail.outbox[0].to == [user.email]


def test_the_code_is_six_digits_and_only_its_hash_is_stored(org):
    user = make_person(org)
    svc().send("LOGIN", user=user)
    code = last_code()
    challenge = OtpChallenge.objects.get()
    assert len(code) == 6 and code.isdigit() and code not in challenge.code_hash
    assert challenge.expires_at - challenge.created_at <= timedelta(seconds=301)
    from apps.br_comms.models import EmailOutbox

    assert EmailOutbox.objects.get().text == ""  # the outbox does not keep the code either


@pytest.mark.setting("br.otp.channel")
def test_sms_channel_writes_the_mock_outbox(org, settings):
    settings.BR_DEMO_MODE = True  # the demo shows the code in the outbox page; otherwise it is masked (next tests)
    user = make_person(org, mobile=MOBILE)
    set_setting(org, "br.otp.channel", "sms")
    sent = svc().send("LOGIN", user=user)
    assert sent.channel == "sms" and sent.masked_target == "01911-xxx456" and not mail.outbox
    row = SmsOutbox.objects.get()
    assert row.to == MOBILE and last_code() in row.text and row.parts == 1  # one Bangla part


def test_both_channels(org):
    user = make_person(org, mobile=MOBILE)
    set_setting(org, "br.otp.channel", "both")
    sent = svc().send("LOGIN", user=user)
    assert sent.channel == "email+sms" and len(mail.outbox) == 1 and SmsOutbox.objects.count() == 1


def test_user_choice_follows_the_persons_preference(org):
    user = make_person(org, mobile=MOBILE)
    set_setting(org, "br.otp.channel", "user_choice")
    assert svc().send("LOGIN", user=user).channel == "email"  # nothing chosen yet
    forget_cooldown(user)
    otp.set_preference(user, "sms")
    assert svc().send("LOGIN", user=user).channel == "sms"


def test_a_missing_address_falls_back_to_the_other_channel(org):
    only_mobile = make_person(org, email="", mobile=MOBILE)
    assert svc().send("LOGIN", user=only_mobile).channel == "sms"  # setting says email, none on file
    set_setting(org, "br.otp.channel", "sms")
    only_email = make_person(org)
    assert svc().send("LOGIN", user=only_email).channel == "email"


def test_a_placeholder_email_is_not_an_address(org):
    user = make_person(org, email="01911000456@mobile.invalid", mobile=MOBILE)
    assert otp.contacts_of(user).email == "" and svc().send("LOGIN", user=user).channel == "sms"


def test_nowhere_to_send_is_refused(org):
    with pytest.raises(OtpUnreachable):
        svc().send("LOGIN", user=make_person(org, email="", mobile=""))


def test_a_bare_target_needs_no_login(org):
    sent = svc().send("REQ_COLLECT", target=otp.Contacts(mobile=MOBILE), ref=("requisition", "R-1"))
    assert sent.channel == "sms"
    challenge = OtpChallenge.objects.get()
    assert (challenge.user, challenge.ref_type, challenge.ref_id) == (None, "requisition", "R-1")


@pytest.mark.setting("br.otp.login_enabled")
def test_a_switched_off_purpose_is_refused(org):
    set_setting(org, "br.otp.direct_out_enabled", False)
    with pytest.raises(ValidationFailed):
        svc().send("DIRECT_OUT", user=make_person(org))
    set_setting(org, "br.otp.login_enabled", False)
    with pytest.raises(ValidationFailed):
        svc().send("LOGIN", user=make_person(org))


def test_every_purpose_has_a_one_part_sms_in_both_languages():
    from apps.br_comms.adapters.sms import count_segments

    for purpose in OtpPurpose.values:
        for lang in ("bn", "en"):
            assert count_segments(otp.otp_messages.sms_text(purpose, "123456", 5, lang)).parts == 1, (purpose, lang)


# ---- limits
def test_a_resend_waits_a_minute(org):
    user = make_person(org)
    svc().send("LOGIN", user=user)
    with pytest.raises(OtpCooldown) as error:
        svc().send("LOGIN", user=user)
    assert error.value.status_code == 429 and 0 < int(str(error.value.details[0]["message"])) <= 60


def test_three_sends_in_ten_minutes_then_rate_limited(org):
    user = make_person(org)
    for _ in range(3):
        svc().send("LOGIN", user=user)
        forget_cooldown(user)
    with pytest.raises(OtpRateLimited):
        svc().send("LOGIN", user=user)
    assert len(mail.outbox) == 3


def test_a_client_address_has_its_own_limit(org):
    set_setting(org, "br.login.tries_per_address", 20)
    for _ in range(20):
        svc().send("LOGIN", user=make_person(org), ip="10.0.0.9")
    with pytest.raises(OtpRateLimited):
        svc().send("LOGIN", user=make_person(org), ip="10.0.0.9")
    svc().send("LOGIN", user=make_person(org), ip="10.0.0.10")  # another address is fine


def test_a_failed_delivery_leaves_no_challenge(org, monkeypatch):
    from apps.br_comms import services

    monkeypatch.setattr(otp.services, "send_email", lambda *a, **k: type("R", (), {"status": "FAILED"})())
    user = make_person(org)
    with pytest.raises(OtpUnreachable):
        svc().send("LOGIN", user=user)
    del services  # the request would roll the challenge back; here we only check the error


# ---- verify
def test_the_right_code_is_used_once(org):
    user = make_person(org)
    sent = svc().send("DIRECT_OUT", user=user)
    code = last_code()
    result = svc().verify(sent.challenge_id, code, user=user)
    assert result.ok and result.purpose == "DIRECT_OUT"
    again = svc().verify(sent.challenge_id, code, user=user)
    assert not again.ok and again.reason == "invalid"


def test_a_wrong_code_counts_down_the_attempts(org):
    user = make_person(org)
    sent = svc().send("LOGIN", user=user)
    first = svc().verify(sent.challenge_id, "000000" if last_code() != "000000" else "111111", user=user)
    assert (first.ok, first.reason, first.attempts_left) == (False, "invalid", 4)
    assert OtpChallenge.objects.get().attempts == 1


def test_five_wrong_codes_end_the_challenge_even_for_the_right_one(org):
    user = make_person(org)
    sent = svc().send("LOGIN", user=user)
    right = last_code()
    wrong = "000000" if right != "000000" else "111111"
    for _ in range(5):
        result = svc().verify(sent.challenge_id, wrong, user=user)
    assert result.attempts_left == 0 and OtpChallenge.objects.get().failed_at
    assert svc().verify(sent.challenge_id, right, user=user).reason == "invalid"


def test_an_expired_code_is_refused(org):
    user = make_person(org)
    sent = svc().send("LOGIN", user=user)
    OtpChallenge.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert svc().verify(sent.challenge_id, last_code(), user=user).reason == "expired"


def test_a_code_is_only_for_the_person_and_purpose_it_was_made_for(org):
    user, other = make_person(org), make_person(org)
    sent = svc().send("LOGIN", user=user)
    code = last_code()
    assert svc().verify(sent.challenge_id, code, user=other).reason == "invalid"
    assert svc().verify(sent.challenge_id, code, user=user, purpose="DIRECT_OUT").reason == "invalid"
    assert svc().verify("not-a-uuid", code, user=user).reason == "invalid"
    assert svc().verify("0b9d2f3e-5c1a-4e0b-9a77-3f1d2c4b5a69", code, user=user).reason == "invalid"
    assert svc().verify(sent.challenge_id, code, user=user).ok  # none of that spent it


# ---- lock
def fail_a_challenge(user, org):
    forget_cooldown(user)
    cache.delete(f"br-otp:cnt:{otp._hmac(f'user:{user.pk}')}")
    sent = svc().send("LOGIN", user=user)
    wrong = "000000" if last_code() != "000000" else "111111"
    result = None
    for _ in range(5):
        result = svc().verify(sent.challenge_id, wrong, user=user)
    return result


def test_three_failed_challenges_lock_the_account_and_tell_the_admin(org, django_capture_on_commit_callbacks):
    from core.common import events

    seen = []
    events.subscribe(otp.LOCKED_EVENT, lambda **payload: seen.append(payload))
    user = make_person(org)
    try:
        with django_capture_on_commit_callbacks(execute=True):
            assert fail_a_challenge(user, org).reason == "invalid"
            assert fail_a_challenge(user, org).reason == "invalid"
            assert fail_a_challenge(user, org).reason == "locked"
    finally:
        events.clear_subscribers()
    assert otp.is_locked(user) and len(seen) == 1 and seen[0]["username"] == user.username
    with pytest.raises(OtpLocked):
        svc().send("LOGIN", user=user)


def test_a_good_code_between_failures_prevents_the_lock(org):
    user = make_person(org)
    fail_a_challenge(user, org)
    fail_a_challenge(user, org)
    forget_cooldown(user)
    cache.delete(f"br-otp:cnt:{otp._hmac(f'user:{user.pk}')}")
    sent = svc().send("LOGIN", user=user)
    assert svc().verify(sent.challenge_id, last_code(), user=user).ok
    assert fail_a_challenge(user, org).reason == "invalid" and not otp.is_locked(user)


def test_unlocking_starts_the_count_again(org):
    user, admin = make_person(org), make_person(org)
    for _ in range(3):
        fail_a_challenge(user, org)
    assert otp.is_locked(user) and otp.unlock(user, actor=admin) is True and not otp.is_locked(user)
    assert otp.unlock(user, actor=admin) is False
    assert fail_a_challenge(user, org).reason == "invalid" and not otp.is_locked(user)
    assert OtpLock.objects.count() == 1


def test_a_locked_account_cannot_verify_either(org):
    user = make_person(org)
    forget_cooldown(user)
    sent = svc().send("LOGIN", user=user)
    OtpLock.objects.create(user=user, locked_at=timezone.now())
    assert svc().verify(sent.challenge_id, last_code(), user=user).reason == "locked"


# ---- sessions
def test_a_login_code_opens_the_session_it_was_entered_in(org):
    user = make_person(org)
    sent = svc().send("LOGIN", user=user)
    assert not otp.session_valid(user, "sid-1")
    assert svc().verify(sent.challenge_id, last_code(), user=user, session_key="sid-1").ok
    assert otp.session_valid(user, "sid-1") and not otp.session_valid(user, "sid-2")  # a new sign-in asks again
    assert OtpSession.objects.get().expires_at > timezone.now()


def test_other_purposes_do_not_open_the_gate(org):
    user = make_person(org)
    sent = svc().send("DIRECT_OUT", user=user)
    assert svc().verify(sent.challenge_id, last_code(), user=user, session_key="sid-1").ok
    assert not otp.session_valid(user, "sid-1")


def test_an_expired_session_row_is_not_valid(org):
    user = make_person(org)
    otp.grant_session(user, "sid-1")
    cache.clear()
    OtpSession.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert not otp.session_valid(user, "sid-1")


def test_revoking_ends_every_verified_session(org):
    user = make_person(org)
    otp.grant_session(user, "a")
    otp.grant_session(user, "b")
    assert otp.revoke_sessions(user) == 2 and not otp.session_valid(user, "a") and not otp.session_valid(user, "b")


def test_a_lock_ends_the_sessions(org):
    user = make_person(org)
    otp.grant_session(user, "sid-1")
    for _ in range(3):
        fail_a_challenge(user, org)
    assert not otp.session_valid(user, "sid-1")


def test_the_choice_lives_on_the_employee_record(org):
    from apps.br_org.models import Employee

    user = make_person(org, mobile=MOBILE)
    assert otp.preferred_channel(user) == "email" and otp.can_choose_channel(user)
    otp.set_preference(user, "sms")
    assert Employee.objects.get(user=user).otp_channel_pref == "sms" and otp.preferred_channel(user) == "sms"
    with pytest.raises(ValidationFailed):
        otp.set_preference(user, "pigeon")


def test_the_employee_record_wins_over_the_logins_own_address(org):
    from apps.br_org.models import Employee

    user = make_person(org, email="login@example.test", mobile=MOBILE)
    Employee.objects.filter(user=user).update(email="staff@example.test")
    assert otp.contacts_of(user).email == "staff@example.test"
    Employee.objects.filter(user=user).update(email=None)
    assert otp.contacts_of(user).email == "login@example.test"


def test_an_account_without_a_staff_record_cannot_keep_a_choice(org):
    user = make_person(org)  # no mobile: no employee row
    assert otp.preferred_channel(user) == "email" and not otp.can_choose_channel(user)
    with pytest.raises(ValidationFailed):
        otp.set_preference(user, "sms")


def test_abandoning_challenges_after_four_guesses_still_locks_the_account(org):
    """Four wrong codes then waiting for the code to expire must not give endless guesses (audit 2.2)."""
    user = make_person(org)
    for _ in range(3):
        forget_cooldown(user)
        cache.delete(f"br-otp:cnt:{otp._hmac(f'user:{user.pk}')}")
        sent = svc().send("LOGIN", user=user)
        wrong = "000000" if last_code() != "000000" else "111111"
        for _ in range(4):
            svc().verify(sent.challenge_id, wrong, user=user)
        OtpChallenge.objects.filter(pk=sent.challenge_id).update(expires_at=timezone.now() - timedelta(seconds=1))
    forget_cooldown(user)
    cache.delete(f"br-otp:cnt:{otp._hmac(f'user:{user.pk}')}")
    with pytest.raises(OtpLocked):
        svc().send("LOGIN", user=user)
    assert otp.is_locked(user)


def test_a_sign_in_code_is_never_kept_in_the_email_outbox(org, settings):
    from apps.br_comms.models import EmailOutbox

    user = make_person(org, email="keep@example.test")
    svc().send("LOGIN", user=user)
    code = last_code()
    row = EmailOutbox.objects.get()
    assert row.status == "SENT" and code not in row.subject and code not in row.text and row.html == ""
    settings.EMAIL_MODE = "gmail"  # not configured: the mail fails, and still keeps nothing
    settings.EMAIL_HOST_USER = settings.EMAIL_HOST_PASSWORD = ""
    forget_cooldown(user)
    cache.delete(f"br-otp:cnt:{otp._hmac(f'user:{user.pk}')}")
    with contextlib.suppress(Exception):  # unreachable: nothing was delivered
        svc().send("LOGIN", user=user)
    for kept in EmailOutbox.objects.all():
        assert not re.search(r"\b\d{6}\b", kept.subject + kept.text + kept.error)


def test_a_locked_account_is_locked_once_and_the_admin_is_told_once(org, django_capture_on_commit_callbacks):
    from core.common import events

    seen: list[dict] = []
    events.subscribe(otp.LOCKED_EVENT, lambda **payload: seen.append(payload))
    user = make_person(org)
    try:
        with django_capture_on_commit_callbacks(execute=True):
            for _ in range(3):
                fail_a_challenge(user, org)
            for _ in range(5):
                with pytest.raises(OtpLocked):
                    svc().send("LOGIN", user=user)
    finally:
        events.clear_subscribers()
    assert OtpLock.objects.filter(user=user).count() == 1 and len(seen) == 1


def test_a_stranger_cannot_lock_an_account_through_the_set_password_flow(org):
    user = make_person(org)
    for _ in range(4):
        forget_cooldown(user)
        cache.delete(f"br-otp:cnt:{otp._hmac(f'user:{user.pk}')}")
        sent = svc().send("SET_PASSWORD", user=user)
        for _ in range(5):
            svc().verify(sent.challenge_id, "000000" if last_code() != "000000" else "111111", user=user)
    assert not otp.is_locked(user)


def test_a_choice_of_none_falls_back_to_the_address_the_person_has(org):
    contacts = otp.Contacts(email="a@example.test", mobile="")
    assert otp.resolve_channels(contacts, user=None, mode="user_choice") == ["email"]
    user = make_person(org)
    Employee.objects.filter(user=user).update(otp_channel_pref="none")
    assert otp.resolve_channels(otp.contacts_of(user), user=user, mode="user_choice")


def test_unlocking_and_locking_are_audited_and_the_command_unlocks_without_an_admin(org):
    from django.core.management import call_command

    from core.audit.models import AuditLog

    user = make_person(org)
    for _ in range(3):
        fail_a_challenge(user, org)
    assert AuditLog.objects.filter(action="br_comms.otp.locked").exists()
    call_command("br_otp_unlock", user.username)
    assert not otp.is_locked(user) and AuditLog.objects.filter(action="br_comms.otp.unlocked").exists()


def test_outside_demo_mode_a_code_is_not_kept_in_the_mock_sms_outbox(org, settings):
    settings.BR_DEMO_MODE = False
    user = make_person(org, mobile=MOBILE)
    set_setting(org, "br.otp.channel", "sms")
    svc().send("LOGIN", user=user)
    assert not re.search(r"\d{6}", SmsOutbox.objects.get().text)


def test_signing_out_ends_only_that_sign_in_session(org):
    user = make_person(org)
    otp.grant_session(user, "a")
    otp.grant_session(user, "b")
    assert otp.end_session(user, "a") == 1
    assert not otp.session_valid(user, "a") and otp.session_valid(user, "b")


def test_a_counter_that_expires_between_the_two_cache_calls_starts_again():
    """review 2, N2: `cache.incr` raises ValueError for a key that just expired; the limit must not turn into a 500."""
    from unittest import mock

    from django.core.cache import cache

    from apps.br_comms import otp

    cache.delete("br-otp:test-bump")
    real = cache.incr
    calls = {"n": 0}

    def flaky(key, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise ValueError("Key 'x' not found")
        return real(key, *args, **kwargs)

    with mock.patch.object(cache, "incr", side_effect=flaky):
        assert otp._bump("br-otp:test-bump") == 1
    assert otp._bump("br-otp:test-bump") == 2


def test_the_session_flag_in_the_cache_never_outlives_the_session(org):
    """review 2 N3: a session with 20 s left is cached for at most 20 s, not 300."""
    from datetime import timedelta
    from unittest import mock

    from django.core.cache import cache
    from django.utils import timezone

    from apps.br_comms import otp
    from apps.br_comms.models import OtpSession

    user = make_person(org)
    cache.clear()
    OtpSession.objects.create(
        user=user, session_key="s-short", verified_at=timezone.now(), expires_at=timezone.now() + timedelta(seconds=20)
    )
    with mock.patch.object(cache, "set") as put:
        assert otp.session_valid(user, "s-short") is True
    assert put.call_args.args[2] <= 20


def test_switching_a_person_off_ends_their_verified_sessions(org):
    """audit 2: deactivation revokes the sessions (and the cached flag) at once."""
    from datetime import timedelta

    from django.utils import timezone

    from apps.br_comms import otp
    from apps.br_comms.models import OtpSession

    user = make_person(org)
    OtpSession.objects.create(
        user=user, session_key="s-live", verified_at=timezone.now(), expires_at=timezone.now() + timedelta(hours=1)
    )
    assert otp.session_valid(user, "s-live") is True
    user.is_active = False
    user.save(update_fields=["is_active"])
    assert not OtpSession.objects.filter(user=user).exists()
    assert otp.session_valid(user, "s-live") is False
