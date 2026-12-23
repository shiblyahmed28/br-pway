import pytest

from apps.br_org.tests.conftest import (
    _mock_keycloak,  # noqa: F401
    admin,  # noqa: F401
    org,  # noqa: F401
    seeded_output,  # noqa: F401
)


@pytest.fixture(autouse=True)
def _fresh_settings_cache():
    from core.settings_registry import selectors

    selectors.bump_version()
    yield


@pytest.fixture(autouse=True)
def _forget_otp_counters():
    """These tests send sign-in codes from one address. The per-address limit lives in the process cache, so clear it
    afterwards: the next test file run by the same worker must not find it used up."""
    from django.core.cache import cache

    yield
    cache.clear()
