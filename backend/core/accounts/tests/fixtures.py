"""pytest fixtures for authenticated API tests (registered through backend/conftest.py)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from rest_framework.test import APIClient

from core.accounts.models import User

from .sign_in import header_for


@pytest.fixture
def api_client() -> APIClient:
    return APIClient(raise_request_exception=False)


@pytest.fixture
def auth_client(db: None) -> Callable[..., APIClient]:
    """`auth_client(user)` -> client signed in as the user; without one, as a new person."""

    def build(user: User | None = None, **fields: Any) -> APIClient:
        if user is None:
            name = fields.pop("username", f"user-{User.objects.count() + 1}")
            user = User.objects.create(username=name, **fields)
        client = APIClient(raise_request_exception=False)
        client.credentials(HTTP_AUTHORIZATION=header_for(user))
        return client

    return build


@pytest.fixture
def user_factory(db: None) -> Callable[..., User]:
    """Local users for tests that need an actor without going through a request."""
    counter = iter(range(1, 10_000))

    def build(**fields: Any) -> User:
        n = next(counter)
        defaults = {"username": f"user{n}", "email": f"user{n}@example.test"}
        return User.objects.create(**{**defaults, **fields})

    return build
