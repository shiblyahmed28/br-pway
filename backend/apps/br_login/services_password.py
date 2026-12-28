"""Passwords: Argon2, at least 8 characters (Admin 12), no common ones, not the own mobile number."""

from __future__ import annotations

from functools import lru_cache

from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import CommonPasswordValidator
from django.core.exceptions import ImproperlyConfigured
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone

from apps.br_org import services as org_services
from apps.br_org.phone import local_form
from core.accounts.models import User
from core.common.exceptions import ValidationFailed
from core.rbac import selectors as rbac_selectors

from .models import LoginAccount

MIN_LENGTH = 8
MIN_LENGTH_ADMIN = 12
MAX_LENGTH = 128
ADMIN_RIGHT = "br.org.manage"  # the right that makes the Admin dashboard, too


def is_admin(user: User) -> bool:
    if user.is_super_admin:
        return True
    try:
        return bool(rbac_selectors.has_permission(user, org_services.br_organization(), ADMIN_RIGHT))
    except ImproperlyConfigured:  # no BR organisation yet
        return False


def _refuse(code: str, en: str, bn: str) -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": "new_password", "code": code, "message": en}])


def validate(user: User, password: str, mobile: str = "") -> None:
    shortest = MIN_LENGTH_ADMIN if is_admin(user) else MIN_LENGTH
    if len(password) < shortest:
        bangla = str(shortest).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
        raise _refuse(
            "too_short",
            f"The password needs at least {shortest} characters.",
            f"পাসওয়ার্ডে কমপক্ষে {bangla}টি অক্ষর লাগবে।",
        )
    if len(password) > MAX_LENGTH:
        raise _refuse("too_long", "The password is too long.", "পাসওয়ার্ড বেশি বড়।")
    digits = local_form(mobile) if mobile else ""
    if digits and digits[1:] in password:
        raise _refuse(
            "own_number", "Do not use your mobile number in the password.", "পাসওয়ার্ডে নিজের মোবাইল নম্বর দেবেন না।"
        )
    try:
        CommonPasswordValidator().validate(password)
    except DjangoValidationError:
        raise _refuse(
            "too_common",
            "This password is easy to guess. Choose another one.",
            "এই পাসওয়ার্ড সহজে অনুমান করা যায়। অন্যটি দিন।",
        ) from None


@lru_cache(maxsize=1)
def _nobody() -> str:
    return make_password("nobody has this password")


def matches(account: LoginAccount | None, password: str) -> bool:
    """Always compares one hash, so an unknown number takes as long as a known one."""
    stored = account.password_hash if account else ""
    right = check_password(password[: MAX_LENGTH + 1], stored or _nobody())
    return right and bool(stored)


def store(user: User, password: str) -> bool:
    """Keep the new password. True when the person had one before."""
    account, _ = LoginAccount.objects.get_or_create(user=user)
    had_one = bool(account.password_hash)
    account.password_hash = make_password(password)
    account.password_set_at = timezone.now()
    account.save(update_fields=["password_hash", "password_set_at"])
    return had_one
