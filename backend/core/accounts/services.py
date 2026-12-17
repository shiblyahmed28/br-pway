"""Writes for the accounts module: just-in-time provisioning from validated token claims."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from datetime import timedelta
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from core.common.exceptions import ApiError

from .models import User

logger = logging.getLogger(__name__)

LAST_LOGIN_REFRESH = timedelta(minutes=5)


class ProvisioningError(ApiError):
    status_code = 401
    code = "not_authenticated"
    default_message = "This account cannot be provisioned."


def _profile_from_claims(claims: Mapping[str, Any]) -> dict[str, str]:
    sub = str(claims["sub"])
    return {
        "username": str(claims.get("preferred_username") or sub)[:150],
        "email": str(claims.get("email") or "")[:254],
        "display_name": str(claims.get("name") or claims.get("preferred_username") or "")[:200],
    }


def provision_user(claims: Mapping[str, Any]) -> User:
    """Return the local user for `claims["sub"]`, creating it on the first request.

    Exactly one row per `sub` even under concurrency: the unique constraint decides and the loser re-reads.
    Profile fields follow Keycloak; `is_active` and `is_super_admin` never come from a token.
    """
    sub = str(claims["sub"])
    profile = _profile_from_claims(claims)
    now = timezone.now()

    user = User.objects.filter(keycloak_sub=sub).first()
    if user is None:
        try:
            with transaction.atomic():
                user = User.objects.create(keycloak_sub=sub, last_login_at=now, **profile)
            return user
        except IntegrityError:
            user = User.objects.filter(keycloak_sub=sub).first()
            if user is None:  # the sub is new but the username belongs to another identity
                logger.warning(
                    "username already used by another Keycloak identity", extra={"username": profile["username"]}
                )
                raise ProvisioningError() from None

    if not user.is_active:
        return user  # authentication rejects it; a deactivated account is not touched by sign-in attempts

    changed = [name for name, value in profile.items() if getattr(user, name) != value]
    stale = user.last_login_at is None or now - user.last_login_at > LAST_LOGIN_REFRESH
    if changed or stale:
        for name in changed:
            setattr(user, name, profile[name])
        user.last_login_at = now if stale else user.last_login_at
        try:
            user.save(update_fields=[*changed, "last_login_at"])
        except IntegrityError:  # renamed to a username another user holds: keep the old one, do not fail the request
            logger.warning("profile update skipped (username conflict)", extra={"user_id": str(user.pk)})
            user.refresh_from_db()
    return user
