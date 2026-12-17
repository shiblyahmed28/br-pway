"""Reads for the accounts module."""

from __future__ import annotations

from typing import Any

from core.organizations.selectors import me_organizations

from .models import User


def get_user_by_sub(sub: str) -> User | None:
    return User.objects.filter(keycloak_sub=sub).first()


def me_payload(user: User) -> dict[str, Any]:
    """The `/me/` response.

    FUTURE(1.2): preferences. FUTURE(1.4): effective permissions per scope.
    """
    return {
        "id": user.pk,
        "username": user.username,
        "email": user.email,
        "display_name": user.display_name,
        "is_active": user.is_active,
        "is_super_admin": user.is_super_admin,
        "last_login_at": user.last_login_at,
        "organizations": me_organizations(user),
        "permissions": [],
    }
