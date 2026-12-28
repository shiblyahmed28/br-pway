"""Phase 0.1: the nine BR apps load and /api/v1/br/ answers 404 JSON (no routes yet), never 500."""

from __future__ import annotations

import pytest
from django.apps import apps
from django.conf import settings
from rest_framework.test import APIClient

BR_APPS = [
    "br_org", "br_comms", "br_login", "br_items", "br_store", "br_transfer", "br_purchase", "br_reports", "br_dash",
    "br_map",
]  # fmt: skip


@pytest.mark.parametrize("label", BR_APPS)
def test_each_br_app_is_installed(label):
    assert apps.get_app_config(label).name == f"apps.{label}"
    assert f"apps.{label}" in settings.BR_APPS and f"apps.{label}" in settings.INSTALLED_APPS


def test_the_br_apps_are_added_once():
    assert len([a for a in settings.INSTALLED_APPS if a.startswith("apps.br_")]) == len(BR_APPS)


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/api/v1/br/", "/api/v1/br/nothing/"])
def test_the_br_mount_answers_404_json_not_500(path):
    response = APIClient().get(path)
    assert response.status_code == 404
    assert response["Content-Type"].startswith("application/json")
