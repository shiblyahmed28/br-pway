"""Choosing a password (D-BR-006): the person asks for a code (by the link they were e-mailed, or by typing their
e-mail or mobile), gets it by e-mail or SMS, and sends it back with the new password. Keycloak keeps the password;
BR never stores it. The request answers the same way whether or not the person exists."""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from django.db import transaction

from apps.br_org import notifiers
from apps.br_org.models import Employee
from apps.br_org.phone import normalise_mobile
from core.accounts import services as accounts_services
from core.accounts.adapters.keycloak_admin import KeycloakAdminError
from core.accounts.models import User
from core.common.exceptions import ServiceUnavailable, ValidationFailed

from . import otp
from .errors import OtpLocked, OtpUnreachable
from .models import OtpPurpose

logger = logging.getLogger(__name__)

POLICY_EN = "The password must have at least 10 characters, with an upper-case letter, a lower-case letter and a digit."
POLICY_BN = "পাসওয়ার্ডে কমপক্ষে ১০টি অক্ষর, একটি বড় হাতের, একটি ছোট হাতের অক্ষর ও একটি সংখ্যা থাকতে হবে।"


def _identity(raw: str) -> tuple[str, str]:
    """(kind, normal form) of what the person typed: `email` or `mobile`; kind `""` when it is neither."""
    text = raw.strip()
    if "@" in text:
        return "email", text.lower()
    mobile = normalise_mobile(text)
    return ("mobile", mobile) if mobile else ("", text.lower())


def _user_for(kind: str, value: str) -> User | None:
    if kind == "email":
        employee = Employee.objects.filter(email__iexact=value, user__isnull=False).select_related("user").first()
        return employee.user if employee else User.objects.filter(email__iexact=value).first()
    if kind == "mobile":
        employee = Employee.objects.filter(mobile=value, user__isnull=False).select_related("user").first()
        return employee.user if employee else None
    return None


def _usable(user: User | None) -> bool:
    return user is not None and user.is_active and not otp.is_locked(user)


ANSWER_SECONDS = 1.5  # sending a mail takes time; no answer comes sooner, so the time does not tell who exists


def request_code(*, identity: str = "", token: str = "", ip: str | None = None) -> dict[str, Any]:
    """`_request_code`, never answered sooner than `ANSWER_SECONDS` when a person typed the identity."""
    start = time.monotonic()
    try:
        return _request_code(identity=identity, token=token, ip=ip)
    finally:
        if not token:
            time.sleep(max(0.0, ANSWER_SECONDS - (time.monotonic() - start)))


def _request_code(*, identity: str = "", token: str = "", ip: str | None = None) -> dict[str, Any]:
    """Send a SET_PASSWORD code to the person named by `token` (the e-mailed link) or `identity` (their e-mail or
    mobile). Returns `{challenge_id, masked_target, resend_after}`, the same shape for a person who does not exist."""
    service = otp.OtpService()
    if token:
        user_id = notifiers.read_token(token)
        user = User.objects.filter(pk=user_id).first() if user_id else None
        key, fake_mask, channel = f"sp-token:{token[:64]}", "***", None
    else:
        kind, value = _identity(identity)
        user = _user_for(kind, value)
        key = f"sp:{value}"
        fake_mask = otp.mask_identity(value) if kind else "***"
        channel = {"email": "email", "mobile": "sms"}.get(kind)
    if _usable(user):
        assert user is not None
        try:
            sent = service.send(OtpPurpose.SET_PASSWORD, user=user, channel=channel, ip=ip, identity_key=key)
            return {
                "challenge_id": sent.challenge_id,
                # what was typed, masked: the stored spelling (Rafiq@ / rafiq@) would tell that the person exists
                "masked_target": sent.masked_target if token else fake_mask,
                "resend_after": sent.resend_after,
            }
        except (OtpUnreachable, OtpLocked):
            pass  # looks like a person who does not exist
    else:
        service._limit(otp._hmac(key), ip)  # the same limits, so the answer cannot tell the two apart
    return {"challenge_id": str(uuid.uuid4()), "masked_target": fake_mask, "resend_after": otp.COOLDOWN_SECONDS}


def set_keycloak_password(user: User, password: str) -> None:
    """Set the person's password in Keycloak (not temporary) through core's adapter (UPSTREAM-002)."""
    try:
        accounts_services.keycloak().set_password(user.keycloak_sub, password)
    except KeycloakAdminError as error:
        if error.status in (400, 422):
            raise ValidationFailed(
                POLICY_EN, message_bn=POLICY_BN,
                details=[{"field": "new_password", "code": "policy", "message": POLICY_EN}],
            ) from None  # fmt: skip
        logger.warning("keycloak password change failed: %s", error)
        raise ServiceUnavailable() from None


def confirm(challenge_id: str, code: str, new_password: str) -> otp.VerifyResult:
    """Check the code, then set the password. A wrong code is returned (not raised) so its attempt is counted; a
    password Keycloak refuses raises, which undoes the use of the code so the person can try another password."""
    if not new_password:
        raise ValidationFailed(
            POLICY_EN, message_bn=POLICY_BN,
            details=[{"field": "new_password", "code": "required", "message": POLICY_EN}],
        )  # fmt: skip
    with transaction.atomic():  # a refused password undoes the use of the code
        result = otp.OtpService().verify(challenge_id, code, purpose=OtpPurpose.SET_PASSWORD)
        if not result.ok:
            return otp.VerifyResult(False, "invalid" if result.reason == "locked" else result.reason)
        user = User.objects.get(pk=result.user_id)
        if not user.is_active:
            return otp.VerifyResult(False, "invalid")
        set_keycloak_password(user, new_password)
        return result


def username_of(result: otp.VerifyResult) -> str:
    """The name to sign in with, told to who just proved to be the person: it may be neither what they typed nor their
    mobile number (D-BR-018)."""
    return str(User.objects.values_list("username", flat=True).get(pk=result.user_id))
