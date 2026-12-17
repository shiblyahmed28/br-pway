"""Authorization matrix over every URL (cross-app suite).

For each route under /api/v1/: it declares explicit permission classes (never the deny-all default), an
anonymous caller gets 401 on every method, and a signed-in user without permissions gets the documented result.
Add new endpoints to EXPECTED when they are built; a route missing from it fails this test on purpose.
"""

from __future__ import annotations

import uuid

import pytest
from django.urls import URLPattern, URLResolver, get_resolver

from core.common.api.permissions import DenyAll

pytestmark = pytest.mark.django_db

METHODS = ["get", "post", "put", "patch", "delete"]

# route -> status for an authenticated user holding NO permissions. 200 = needs authentication only.
EXPECTED: dict[str, int] = {
    "api/v1/me/": 200,
}


def _routes(patterns, prefix=""):
    for pattern in patterns:
        route = prefix + str(pattern.pattern)
        if isinstance(pattern, URLResolver):
            yield from _routes(pattern.url_patterns, route)
        elif isinstance(pattern, URLPattern):
            yield route, pattern.callback


def api_routes():
    return sorted((r, cb) for r, cb in _routes(get_resolver().url_patterns) if r.startswith("api/v1/"))


def concrete(route: str) -> str:
    import re

    return "/" + re.sub(r"<[^>]+>", str(uuid.uuid4()), route)


def test_every_api_route_is_in_the_matrix():
    assert {r for r, _ in api_routes()} == set(EXPECTED), "add the new route to EXPECTED with its permission outcome"


@pytest.mark.parametrize(("route", "callback"), api_routes(), ids=lambda v: v if isinstance(v, str) else "")
def test_route_declares_its_own_permission(route, callback):
    view_class = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
    assert view_class is not None, f"{route} is not a DRF view"
    classes = list(view_class.permission_classes)
    assert classes and DenyAll not in classes, f"{route} must declare explicit permission classes"


@pytest.mark.parametrize(("route", "callback"), api_routes(), ids=lambda v: v if isinstance(v, str) else "")
def test_anonymous_is_401_on_every_method(route, callback, api_client):
    for method in METHODS:
        res = getattr(api_client, method)(concrete(route))
        assert res.status_code in (401,), f"{method.upper()} /{route} -> {res.status_code}"
        assert res.json()["error"]["code"] == "not_authenticated"


@pytest.mark.parametrize(("route", "callback"), api_routes(), ids=lambda v: v if isinstance(v, str) else "")
def test_authenticated_without_permissions(route, callback, auth_client):
    res = auth_client().get(concrete(route))
    assert res.status_code == EXPECTED[route], f"/{route} -> {res.status_code}"


def test_public_routes_are_exactly_health_and_docs(api_client):
    public = {"api/health/live", "api/health/ready", "api/schema/", "api/docs/"}
    assert api_client.get("/api/health/live").status_code == 200
    assert {r for r, _ in _routes(get_resolver().url_patterns) if not r.startswith("api/v1/")} == public
