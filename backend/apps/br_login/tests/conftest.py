import pytest

from apps.br_comms.tests.conftest import _clean_cache, _comms_settings, _fresh_settings_cache  # noqa: F401
from apps.br_org.tests.conftest import _demo_password, org, seeded_output  # noqa: F401


@pytest.fixture(autouse=True)
def _sms(settings):
    settings.OTP_FIXED_CODE = ""
    settings.BR_DEMO_MODE = True  # outside the demo the outbox hides the codes the tests read
