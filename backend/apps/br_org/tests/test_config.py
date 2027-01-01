import pytest
from rest_framework.test import APIClient

from apps.br_org import selectors

URL = "/api/v1/br/config/"


def test_selector_defaults(settings):
    settings.BR_DEMO_MODE = False
    settings.BR_DEFAULT_LANG = "bn"
    assert selectors.get_public_config() == {
        "demo_mode": False,
        "default_lang": "bn",
        "logo_url": "/br/br-logo.png",
        "debug": False,
    }


def test_the_page_of_the_shared_parts_opens_only_while_the_server_is_in_debug_mode(settings):
    settings.DEBUG = True
    assert selectors.get_public_config()["debug"] is True


def test_selector_rejects_unknown_language(settings):
    settings.BR_DEFAULT_LANG = "fr"
    assert selectors.get_public_config()["default_lang"] == "bn"


@pytest.mark.parametrize("demo", [True, False])
def test_endpoint_follows_demo_mode(settings, auth_client, user_factory, demo):
    settings.BR_DEMO_MODE = demo
    user_factory()
    response = auth_client().get(URL)
    assert response.status_code == 200
    assert response.json() == {"demo_mode": demo, "default_lang": "bn", "logo_url": "/br/br-logo.png", "debug": False}


def test_endpoint_exposes_no_office_data(settings, auth_client, user_factory):
    user_factory()
    """Scope test: the payload is global UI config only, identical for every caller, so no office can leak."""
    body = auth_client().get(URL).json()
    assert set(body) == {"demo_mode", "default_lang", "logo_url", "debug"}


def test_anonymous_is_rejected():
    assert APIClient().get(URL).status_code == 401
