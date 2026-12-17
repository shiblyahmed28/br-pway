"""Keycloak Admin API behind an adapter (AGENTS.md: external systems sit behind an interface with a mock).

Only what the product needs today: create/find a user and set a password, delete a user. Used by `seed_demo` (the
demo users live in Keycloak, which owns passwords). Chosen by `settings.ADAPTERS["keycloak_admin"]`: `mock` (default,
in memory; tests) or `http` (the dev stack). FUTURE(1.3): user administration from the UI (create, deactivate, reset).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from django.conf import settings

from core.common.adapters import Adapter, registry


class KeycloakAdminError(RuntimeError):
    """The Admin API refused or could not be reached. The message never contains a secret."""


@dataclass(frozen=True)
class KeycloakUserSpec:
    username: str
    email: str
    first_name: str
    last_name: str
    password: str  # write-only: never logged, never read back


def _reason(exc: urllib.error.HTTPError) -> str:
    """Keycloak's `errorMessage` (e.g. "User exists with same email"); never contains what we sent."""
    try:
        body = json.loads(exc.read() or b"{}")
        message = body.get("errorMessage") or body.get("error_description") or body.get("error")
    except (ValueError, AttributeError):
        return ""
    return f": {str(message)[:200]}" if message else ""


class KeycloakAdminAdapter(Adapter):
    def ensure_user(self, spec: KeycloakUserSpec) -> bool:
        """Create the user (with the password) if missing; an existing user is left as it is. True when created."""
        raise NotImplementedError

    def delete_user(self, username: str) -> bool:
        """Delete the user. True when it existed."""
        raise NotImplementedError


class MockKeycloakAdmin(KeycloakAdminAdapter):
    """In memory, shared by all instances so a test can look at what a seeder did."""

    users: dict[str, KeycloakUserSpec] = {}

    @classmethod
    def clear(cls) -> None:
        cls.users.clear()

    def ensure_user(self, spec: KeycloakUserSpec) -> bool:
        created = spec.username not in self.users
        self.users[spec.username] = spec
        return created

    def delete_user(self, username: str) -> bool:
        return self.users.pop(username, None) is not None


class HttpKeycloakAdmin(KeycloakAdminAdapter):
    """Real Admin API, authenticated as the `si-admin` service account (client credentials)."""

    def __init__(self, timeout: float = 10.0) -> None:
        self.timeout = timeout
        self.base = settings.KEYCLOAK_URL
        self.realm = settings.KEYCLOAK_REALM
        self._token = ""

    def _call(
        self, method: str, url: str, body: dict[str, Any] | None = None, form: dict[str, str] | None = None
    ) -> tuple[int, Any, Any]:
        headers = {"Accept": "application/json"}
        data: bytes | None = None
        if form is not None:
            data = urllib.parse.urlencode(form).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)  # noqa: S310  (configured URL)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:  # noqa: S310
                raw = response.read()
                return response.status, (json.loads(raw) if raw else None), response.headers
        except urllib.error.HTTPError as exc:
            raise KeycloakAdminError(
                f"Keycloak {method} {urllib.parse.urlparse(url).path} answered {exc.code}{_reason(exc)}"
            ) from None
        except (urllib.error.URLError, TimeoutError) as exc:
            raise KeycloakAdminError(f"Keycloak is not reachable: {exc}") from None

    def _login(self) -> None:
        if self._token:
            return
        if not settings.KEYCLOAK_ADMIN_CLIENT_SECRET:
            raise KeycloakAdminError("KEYCLOAK_ADMIN_CLIENT_SECRET is not set in .env")
        _, payload, _ = self._call(
            "POST",
            f"{self.base}/realms/{self.realm}/protocol/openid-connect/token",
            form={
                "grant_type": "client_credentials",
                "client_id": settings.KEYCLOAK_ADMIN_CLIENT_ID,
                "client_secret": settings.KEYCLOAK_ADMIN_CLIENT_SECRET,
            },
        )
        self._token = str(payload["access_token"])

    def _find(self, username: str) -> str | None:
        query = urllib.parse.urlencode({"username": username, "exact": "true"})
        _, users, _ = self._call("GET", f"{self.base}/admin/realms/{self.realm}/users?{query}")
        return str(users[0]["id"]) if users else None

    def ensure_user(self, spec: KeycloakUserSpec) -> bool:
        self._login()
        if self._find(spec.username) is not None:
            return False  # keep what is there: the realm keeps a password history, and people may have changed theirs
        self._call(
            "POST",
            f"{self.base}/admin/realms/{self.realm}/users",
            body={
                "username": spec.username,
                "email": spec.email,
                "firstName": spec.first_name,
                "lastName": spec.last_name,
                "enabled": True,
                "emailVerified": True,
                "requiredActions": [],
                "credentials": [{"type": "password", "value": spec.password, "temporary": False}],
            },
        )
        return True

    def delete_user(self, username: str) -> bool:
        self._login()
        user_id = self._find(username)
        if user_id is None:
            return False
        self._call("DELETE", f"{self.base}/admin/realms/{self.realm}/users/{user_id}")
        return True


registry.register("keycloak_admin", "mock", MockKeycloakAdmin)
registry.register("keycloak_admin", "http", HttpKeycloakAdmin)
