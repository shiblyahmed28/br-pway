"""Demo users in Keycloak (docs/MANUALS.md "Demo credentials"). Passwords are demo-only and live in Keycloak, not here.

Local `accounts_user` rows are created on first login (just-in-time, D-029). FUTURE(1.1+): organization membership,
roles and warehouse scope for these users are seeded by the seeders of `organizations` and `rbac`.
"""

from __future__ import annotations

import os
from typing import cast

from django.conf import settings
from django.core.management.base import CommandError

from core.common.adapters import registry
from core.common.seeding import SeedContext, SeedResult, seeder

from .adapters.keycloak_admin import KeycloakAdminAdapter, KeycloakUserSpec

# Same list as docs/MANUALS.md. (username, role label)
DEMO_USERS = (
    ("superadmin", "Super Admin"),
    ("orgadmin", "Organization Admin"),
    ("nazrul", "Store In-Charge"),
    ("abul", "Store Keeper"),
    ("moinal", "Store Keeper"),
    ("hossain", "Store Keeper"),
    ("kamrul", "Store Keeper"),
    ("sumi", "Supervisor"),
    ("rahima", "Requisitioner"),
    ("mgmt", "Management"),
    ("guard", "Gate Guard"),
    ("demo2admin", "Second Org Admin"),
)

# Demo-only credential published in docs/MANUALS.md. On a server that is not in development mode (DEBUG off) the
# password must come from SEED_DEMO_PASSWORD so a public demo never ships with the published one by accident.
_DEV_DEMO_PASSWORD = "Demo@12345"  # noqa: S105


def demo_password() -> str:
    from_env = os.environ.get("SEED_DEMO_PASSWORD", "")
    if from_env:
        return from_env
    if settings.DEBUG:
        return _DEV_DEMO_PASSWORD
    raise CommandError("DEBUG is off: set SEED_DEMO_PASSWORD in .env to choose the password of the demo users.")


def _adapter() -> KeycloakAdminAdapter:
    return cast(KeycloakAdminAdapter, registry.get("keycloak_admin"))


def _spec(username: str, role: str, password: str) -> KeycloakUserSpec:
    return KeycloakUserSpec(
        username=username,
        email=f"{username}@demo.invalid",
        first_name=username.title(),
        last_name=role,
        password=password,
    )


# No reset: the demo users are identities, and deleting them in Keycloak would give them new ids, so the local rows
# created at their first sign-in (D-029) would no longer match and they could not sign in again. `--reset` therefore
# leaves them alone; `make down v=-v` starts from nothing. FUTURE(1.1): reset clears the seeded business data.
@seeder("accounts", order=10)
def seed_users(ctx: SeedContext) -> SeedResult:
    adapter = _adapter()
    password = demo_password()
    created = sum(1 for username, role in DEMO_USERS if adapter.ensure_user(_spec(username, role, password)))
    return SeedResult(created=created, existing=len(DEMO_USERS) - created)
