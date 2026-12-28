"""The OTP service (D-BR-006): one place that makes, sends and checks one-time codes for every purpose (sign-in, direct
stock out, requisition collection, set password, mobile sign-in).

Rules (docs/modules/br_comms.md): 6 digits; only an HMAC of the code is stored; valid 5 minutes; 5 attempts; 60 s
before a resend; 3 sends per 10 minutes per person or address; 3 failed challenges in a row lock the account until an
administrator unlocks it. The channel comes from the setting `br.otp.channel` and the person's own choice.
A wrong code is returned as a result, never raised, so nothing around the attempt counter can undo it.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import time
import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone

from apps.br_org import services as org_services
from apps.br_org.models import Employee
from apps.br_org.phone import local_form
from core.accounts.models import User
from core.audit import services as audit
from core.common import events
from core.common.exceptions import ValidationFailed
from core.settings_registry import selectors as settings_selectors

from . import otp_messages, services
from .adapters import NotConfigured
from .errors import OtpCooldown, OtpLocked, OtpRateLimited, OtpUnreachable
from .models import (
    EmailStatus,
    OtpChallenge,
    OtpLock,
    OtpPurpose,
    OtpSession,
    SmsStatus,
)

logger = logging.getLogger(__name__)

CODE_LENGTH = 6
TTL_SECONDS = 300  # a code is valid for 5 minutes
MAX_ATTEMPTS = 5
COOLDOWN_SECONDS = 60  # before the next code may be asked for
MAX_SENDS = 3  # per person or address ...
WINDOW_SECONDS = 600  # ... in 10 minutes
LOCK_AFTER = 3  # failed challenges in a row
LOCKED_EVENT = "br.otp.locked"
PLACEHOLDER_DOMAIN = "@mobile.invalid"  # the e-mail of a person who has only a mobile number (1.4)
ENABLED_SETTING = {
    OtpPurpose.LOGIN: "br.otp.login_enabled",
    OtpPurpose.DIRECT_OUT: "br.otp.direct_out_enabled",
    OtpPurpose.REQ_COLLECT: "br.otp.req_collect_enabled",
    OtpPurpose.MOBILE_SIGNIN: "br.otp.mobile_signin_enabled",
}


# ---------------------------------------------------------------- small helpers
def _hmac(value: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


def mask_email(address: str) -> str:
    """`rafiq@example.com` -> `r***@example.com`."""
    name, _, domain = address.partition("@")
    return f"{name[:1]}***@{domain}"


def mask_mobile(mobile: str) -> str:
    """`+8801819000456` -> `01819-xxx456`."""
    local = local_form(mobile) if mobile.startswith("+880") else mobile
    return f"{local[:5]}-xxx{local[-3:]}"


def mask_identity(identity: str) -> str:
    """The mask of whatever a person typed, for an answer that must look the same whether or not they exist."""
    if "@" in identity:
        return mask_email(identity)
    return mask_mobile(identity if identity.startswith("+") else "+88" + identity.lstrip("+"))


def enabled(purpose: str) -> bool:
    key = ENABLED_SETTING.get(OtpPurpose(purpose))
    return True if key is None else bool(settings_selectors.get(key, org=org_services.br_organization()))


def channel_mode() -> str:
    """SMS, unless the Admin chose otherwise. Without an SMS provider the untouched default means e-mail: codes that
    nobody receives would lock everybody out, the Admin too (D-BR-124)."""
    try:
        found = settings_selectors.resolve("br.otp.channel", org=org_services.br_organization())
        if found.source == settings_selectors.DEFAULT and settings.SMS_PROVIDER == "mock":
            return "email"
        return str(found.value)
    except ImproperlyConfigured:  # no BR organization (`br_setup` has not run): the default
        return "email"


def language_of(user: User | None) -> str:
    prefs = getattr(user, "preferences", None) if user is not None else None
    language = getattr(prefs, "language", "")
    return language if language in ("bn", "en") else str(getattr(settings, "BR_DEFAULT_LANG", "bn"))


SESSION_REF = "session"  # `ref_type` of a LOGIN challenge: `ref_id` is the Keycloak sid that asked


def _bump(key: str) -> int:
    """Add one to a counter that lives for the window. A counter that expires between the two cache calls is
    started again instead of raising (review 2, N2)."""
    cache.add(key, 0, WINDOW_SECONDS)
    try:
        return int(cache.incr(key))
    except ValueError:  # the key expired just now
        cache.add(key, 0, WINDOW_SECONDS)
        return int(cache.incr(key))


@dataclass(frozen=True)
class Contacts:
    email: str = ""
    mobile: str = ""  # +8801XXXXXXXXX


def _employee_of(user: User) -> Employee | None:
    return Employee.objects.filter(user=user).first()


def contacts_of(user: User) -> Contacts:
    """Where a code can go: the employee's e-mail and mobile (the HRM record), else the login's own e-mail."""
    employee = _employee_of(user)
    email = (employee.email if employee and employee.email else "") or user.email or ""
    if not email or "@" not in email or email.endswith(PLACEHOLDER_DOMAIN):
        email = ""
    return Contacts(email=email, mobile=employee.mobile if employee and employee.mobile else "")


def preferred_channel(user: User) -> str:
    """The person's own choice, used when `br.otp.channel` is `user_choice`: `Employee.otp_channel_pref`."""
    employee = _employee_of(user)
    return str(employee.otp_channel_pref) if employee else "email"


def can_choose_channel(user: User) -> bool:
    return _employee_of(user) is not None


def set_preference(user: User, channel: str) -> str:
    if channel not in ("email", "sms"):
        raise ValidationFailed(
            "Choose e-mail or SMS.", message_bn="ইমেইল বা এসএমএস বেছে নিন।",
            details=[{"field": "channel", "code": "invalid", "message": "Choose e-mail or SMS."}],
        )  # fmt: skip
    employee = _employee_of(user)
    if employee is None:
        raise ValidationFailed(
            "This account has no staff record to keep the choice in.",
            message_bn="এই অ্যাকাউন্টের কোনো কর্মী রেকর্ড নেই।", code="no_employee",
        )  # fmt: skip
    employee.otp_channel_pref = channel
    employee.save(update_fields=["otp_channel_pref"])
    return channel


def resolve_channels(contacts: Contacts, *, user: User | None, mode: str | None = None) -> list[str]:
    """The channels a code goes by: the setting (or `mode`), then the person's choice for `user_choice`; a channel
    with no address falls back to the other one; none left refuses."""
    mode = mode or channel_mode()
    if mode == "user_choice":
        wanted = [preferred_channel(user) if user else "email"]
    elif mode == "both":
        wanted = ["email", "sms"]
    else:
        wanted = [mode if mode in ("email", "sms") else "email"]
    wanted = [c for c in wanted if c in ("email", "sms")] or ["email"]  # a choice of "none" is no preference
    have = {"email": bool(contacts.email), "sms": bool(contacts.mobile)}
    chosen = [c for c in wanted if have[c]] or [c for c in ("email", "sms") if have[c]]
    if not chosen:
        raise OtpUnreachable()
    return chosen


def masked_target(contacts: Contacts, channels: list[str]) -> str:
    parts = []
    if "email" in channels:
        parts.append(mask_email(contacts.email))
    if "sms" in channels:
        parts.append(mask_mobile(contacts.mobile))
    return ", ".join(parts)


# ---------------------------------------------------------------- results
@dataclass(frozen=True)
class SendResult:
    challenge_id: str
    channel: str  # email, sms or email+sms
    masked_target: str
    resend_after: int = COOLDOWN_SECONDS


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    reason: str = ""  # invalid, expired, locked ("" when ok)
    attempts_left: int | None = None
    purpose: str = ""
    user_id: Any = None
    extra: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------- locks and sessions
def active_lock(user: User) -> OtpLock | None:
    return OtpLock.objects.filter(user=user, unlocked_at__isnull=True).first()


def is_locked(user: User) -> bool:
    return active_lock(user) is not None


def _session_cache_key(user_id: Any, key: str) -> str:
    return f"br-otp-ok:{user_id}:{key}"


def session_valid(user: User, key: str) -> bool:
    """Has this sign-in session passed the login code? Cached for a short while; `revoke_sessions` clears it."""
    ck = _session_cache_key(user.pk, key)
    if cache.get(ck):
        return True
    left = (
        OtpSession.objects.filter(user=user, session_key=key, expires_at__gt=timezone.now())
        .values_list("expires_at", flat=True)
        .first()
    )
    if left is None:
        return False
    cache.set(ck, 1, max(1, min(300, int((left - timezone.now()).total_seconds()))))  # never outlives the session
    return True


def grant_session(user: User, key: str) -> OtpSession:
    now = timezone.now()
    row, _ = OtpSession.objects.update_or_create(
        user=user, session_key=key,
        defaults={"verified_at": now, "expires_at": now + timedelta(seconds=settings.SESSION_DENY_SECONDS)},
    )  # fmt: skip
    cache.set(_session_cache_key(user.pk, key), 1, max(1, min(300, int(settings.SESSION_DENY_SECONDS))))
    return row


def end_session(user: User, key: str) -> int:
    """The person signed out: this sign-in's verified session ends at once (D-BR-048 (3))."""
    cache.delete(_session_cache_key(user.pk, key))
    return OtpSession.objects.filter(user=user, session_key=key).delete()[0]


def revoke_sessions(user: User) -> int:
    """End every verified session of the person: their next request asks for a code again."""
    keys = list(OtpSession.objects.filter(user=user).values_list("session_key", flat=True))
    cache.delete_many([_session_cache_key(user.pk, k) for k in keys])
    return OtpSession.objects.filter(user=user).delete()[0]


def _lock_if_failed_in_a_row(user: User) -> None:
    """Lock the account when its latest `LOCK_AFTER` challenges (since the last unlock) all ran out of attempts.
    Only sign-in style codes count: a set-password code is asked for by someone who is not signed in, so a stranger
    could otherwise lock a person out. Already locked: nothing more happens (no second lock, no second alert)."""
    if is_locked(user):
        return
    since = (
        OtpLock.objects.filter(user=user, unlocked_at__isnull=False)
        .order_by("-unlocked_at")
        .values_list("unlocked_at", flat=True)
        .first()
    )
    challenges = OtpChallenge.objects.filter(user=user).exclude(purpose=OtpPurpose.SET_PASSWORD)
    if since:
        challenges = challenges.filter(created_at__gt=since)
    last = list(challenges.order_by("-created_at")[:LOCK_AFTER])
    now = timezone.now()
    # failed = out of attempts, or expired after wrong guesses (4 guesses, then waiting, must not go on for ever)
    if len(last) < LOCK_AFTER or not all(
        c.failed_at or (c.attempts > 0 and c.consumed_at is None and c.expires_at < now) for c in last
    ):
        return
    OtpLock.objects.create(user=user, locked_at=timezone.now())
    revoke_sessions(user)
    logger.warning("otp: account %s locked after %s failed codes in a row", user.username, LOCK_AFTER)
    audit.record(None, "br_comms.otp.locked", user, {"after": LOCK_AFTER}, organization=org_services.br_organization())
    events.publish(LOCKED_EVENT, user_id=str(user.pk), username=user.username)


def unlock(user: User, *, actor: User | None) -> bool:
    """An administrator opens a locked account. True when it was locked."""
    changed = OtpLock.objects.filter(user=user, unlocked_at__isnull=True).update(
        unlocked_at=timezone.now(), unlocked_by=actor
    )
    if changed:
        audit.record(actor, "br_comms.otp.unlocked", user, {}, organization=org_services.br_organization())
    return bool(changed)


# ---------------------------------------------------------------- the service
class OtpService:
    """`OtpService().send(...)` and `.verify(...)`."""

    def send(
        self,
        purpose: str,
        *,
        user: User | None = None,
        employee: Employee | None = None,
        target: Contacts | None = None,
        ref: tuple[str, str] | None = None,
        channel: str | None = None,
        ip: str | None = None,
        identity_key: str | None = None,
    ) -> SendResult:
        """Make a code and send it. The person is a `user`, an `employee` (their login), or a bare `target` (a
        requisition receiver who has no login). `channel` forces `email`, `sms` or `both`; else the setting decides.
        Raises `OtpLocked`, `OtpCooldown`, `OtpRateLimited`, `OtpUnreachable`."""
        purpose = str(OtpPurpose(purpose))
        if user is None and employee is not None:
            user = employee.user
        if user is not None:
            _lock_if_failed_in_a_row(user)
        if user is not None and is_locked(user):
            raise OtpLocked()
        if purpose != OtpPurpose.SET_PASSWORD and not enabled(purpose):
            raise ValidationFailed(
                "This kind of code is switched off.", message_bn="এই ধরনের কোড বন্ধ আছে।", code="otp_disabled"
            )
        if user is not None:
            contacts = contacts_of(user)
        elif employee is not None:
            contacts = Contacts(email=employee.email or "", mobile=employee.mobile or "")
        elif target is not None:
            contacts = target
        else:
            raise OtpUnreachable()
        channels = resolve_channels(contacts, user=user, mode=channel)
        key = _hmac(identity_key or (f"user:{user.pk}" if user else f"to:{contacts.email}|{contacts.mobile}"))
        self._limit(key, ip)

        code = "".join(secrets.choice("0123456789") for _ in range(CODE_LENGTH))
        challenge_id = uuid.uuid4()
        language = language_of(user)
        mask = masked_target(contacts, channels)
        with transaction.atomic():  # a code that could not be sent leaves no challenge behind
            challenge = self._create_and_deliver(
                challenge_id, purpose, code, user, contacts, channels, language, mask, key, ref, ip
            )
        return SendResult(str(challenge.pk), challenge.channel, mask)

    def _create_and_deliver(
        self,
        challenge_id: uuid.UUID,
        purpose: str,
        code: str,
        user: User | None,
        contacts: Contacts,
        channels: list[str],
        language: str,
        mask: str,
        key: str,
        ref: tuple[str, str] | None,
        ip: str | None,
    ) -> OtpChallenge:
        challenge = OtpChallenge.objects.create(
            id=challenge_id, purpose=purpose, user=user, channel="+".join(channels), target_mask=mask,
            target_key=key, code_hash=_hmac(f"{challenge_id}:{code}"),
            expires_at=timezone.now() + timedelta(seconds=TTL_SECONDS),
            ref_type=ref[0] if ref else "", ref_id=ref[1] if ref else "", ip=ip,
        )  # fmt: skip
        if not self._deliver(purpose, code, contacts, channels, language):
            raise OtpUnreachable(
                "The code could not be sent. Try again in a moment.",
                message_bn="কোড পাঠানো যায়নি। একটু পরে আবার চেষ্টা করুন।",
            )
        return challenge

    @staticmethod
    def _limit(key: str, ip: str | None) -> None:
        now = time.time()
        if ip:
            ip_key = f"br-otp:ip:{ip}"
            if _bump(ip_key) > int(
                settings_selectors.get("br.login.tries_per_address", org=org_services.br_organization())
            ):
                raise OtpRateLimited()
        cool = f"br-otp:cool:{key}"
        if not cache.add(cool, now + COOLDOWN_SECONDS, COOLDOWN_SECONDS):
            left = max(1, int((cache.get(cool) or now + COOLDOWN_SECONDS) - now))
            error = OtpCooldown()
            error.details = [{"field": "resend_after", "code": "cooldown", "message": str(left)}]
            raise error
        count = f"br-otp:cnt:{key}"
        if _bump(count) > MAX_SENDS:
            raise OtpRateLimited()

    @staticmethod
    def _deliver(purpose: str, code: str, contacts: Contacts, channels: list[str], language: str) -> bool:
        minutes = TTL_SECONDS // 60
        delivered = False
        if "email" in channels:
            subject, body = otp_messages.email_text(purpose, code, minutes, language)
            delivered |= (
                services.send_email(contacts.email, subject, body, urgent=True, sensitive=True).status
                == EmailStatus.SENT
            )
        if "sms" in channels:
            try:
                result = services.send_sms(
                    contacts.mobile, otp_messages.sms_text(purpose, code, minutes, language), sensitive=True
                )
                delivered |= result.status in (SmsStatus.MOCKED, SmsStatus.SENT)
            except NotConfigured as error:
                logger.warning("otp sms not sent: %s", error)
        return delivered

    def verify(
        self,
        challenge_id: str,
        code: str,
        *,
        user: User | None = None,
        purpose: str | None = None,
        session_key: str | None = None,
    ) -> VerifyResult:
        """Check a code. `user` (a signed-in caller) must be the person the code was made for. A right LOGIN code
        opens the gate for `session_key`. Never raises for a wrong code: see the module note."""
        try:
            cid = uuid.UUID(str(challenge_id))
        except ValueError:
            return VerifyResult(False, "invalid")
        with transaction.atomic():
            challenge = OtpChallenge.objects.select_for_update().filter(pk=cid).first()
            if challenge is None or (purpose and challenge.purpose != purpose):
                return VerifyResult(False, "invalid")
            if user is not None and challenge.user_id != user.pk:
                return VerifyResult(False, "invalid")
            if challenge.user is not None and is_locked(challenge.user):
                return VerifyResult(False, "locked")
            if challenge.consumed_at or challenge.failed_at:
                return VerifyResult(False, "invalid")
            if (  # a LOGIN code made for one sign-in cannot open another one of the same person
                challenge.purpose == OtpPurpose.LOGIN
                and challenge.ref_type == SESSION_REF
                and session_key
                and challenge.ref_id != session_key[:64]
            ):
                return VerifyResult(False, "invalid")
            if challenge.expires_at <= timezone.now():
                return VerifyResult(False, "expired")
            right = hmac.compare_digest(challenge.code_hash, _hmac(f"{challenge.pk}:{code.strip()}"))
            if not right:
                challenge.attempts += 1
                if challenge.attempts >= MAX_ATTEMPTS:
                    challenge.failed_at = timezone.now()
                challenge.save(update_fields=["attempts", "failed_at"])
                if challenge.failed_at and challenge.user is not None:
                    _lock_if_failed_in_a_row(challenge.user)
                    if is_locked(challenge.user):
                        return VerifyResult(False, "locked")
                return VerifyResult(False, "invalid", attempts_left=max(0, MAX_ATTEMPTS - challenge.attempts))
            challenge.consumed_at = timezone.now()
            challenge.save(update_fields=["consumed_at"])
            if challenge.purpose == OtpPurpose.LOGIN and challenge.user is not None and session_key:
                grant_session(challenge.user, session_key)
            return VerifyResult(True, purpose=challenge.purpose, user_id=challenge.user_id)
