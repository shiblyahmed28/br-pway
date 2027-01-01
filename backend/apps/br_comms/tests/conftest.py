import pytest

from apps.br_org.tests.conftest import _demo_password, org, seeded_output  # noqa: F401  (the seeded BR organization)


@pytest.fixture(autouse=True)
def _comms_settings(settings):
    settings.EMAIL_MODE = "mailpit"
    settings.SMS_PROVIDER = "mock"
    settings.SMS_API_KEY = settings.SMS_SENDER_ID = ""
    settings.PUSH_PROVIDER, settings.FCM_SERVICE_ACCOUNT_FILE = "mock", ""
    settings.BR_DEMO_MODE = False


@pytest.fixture(autouse=True)
def _fresh_settings_cache():
    """A setting changed inside a test is rolled back in the database but not in the settings cache."""
    from core.settings_registry import selectors

    selectors.bump_version()
    yield
    selectors.bump_version()


@pytest.fixture(autouse=True)
def _clean_cache():
    """Rate-limit counters and cooldowns live in the cache; every test starts without them."""
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()
