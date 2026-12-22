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
