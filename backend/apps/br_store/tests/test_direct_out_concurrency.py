"""4.2: two people confirming one direct out at the same moment post it once, with one challan number. In its own module
because it commits for real (the database is emptied after it)."""

from __future__ import annotations

import os
import threading
import uuid
from decimal import Decimal as D
from io import StringIO
from unittest import mock

import pytest
from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.test.utils import override_settings

from apps.br_items.tests.world import build_store
from apps.br_org import services as org_services
from apps.br_org.tests.test_api import send
from apps.br_store import services_out
from apps.br_store.models import BrIssueInfo
from apps.br_store.tests.test_direct_out import URL, World
from apps.inventory.models import InventoryBalance, InventoryMovement
from core.accounts.adapters.keycloak_admin import MockKeycloakAdmin
from core.accounts.models import User

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def org(transactional_db):
    """The demo organogram made for real (committed), because the two threads use their own connections; pytest-django
    empties the database after the test."""
    MockKeycloakAdmin.clear()
    User.objects.create(keycloak_sub="sub-seed-super", username="seed-super", is_super_admin=True)
    with (
        override_settings(
            BR_DEMO_MODE=True, BR_SEED_ITEMS=False, ADAPTERS={**settings.ADAPTERS, "keycloak_admin": "mock"}
        ),
        mock.patch.dict(os.environ, {"SEED_DEMO_PASSWORD": "Demo@12345"}),
    ):
        call_command("seed_br_demo", stdout=StringIO())
    return org_services.br_organization()


def test_two_parallel_confirms_post_once_with_one_challan(org):
    store = build_store(org)
    world = World(org, store)
    world.stock(100)
    world.incharge_off()
    world.set("br.otp.direct_out_enabled", False)
    made = send(world.sk, "post", URL, world.body(10)).json()
    pk = made["id"]
    send(world.sk, "post", f"{URL}{pk}/submit/")
    outcomes: list[str] = []
    barrier = threading.Barrier(2)

    def confirm() -> None:
        try:
            barrier.wait(timeout=20)
            services_out.confirm(world.keeper, org, uuid.UUID(pk))
            outcomes.append("posted")
        except Exception as error:
            outcomes.append(type(error).__name__)
        finally:
            connection.close()

    threads = [threading.Thread(target=confirm) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert sorted(outcomes) == ["InvalidState", "posted"], outcomes
    assert InventoryMovement.objects.filter(txn__document__pk=pk).count() == 1
    assert BrIssueInfo.objects.exclude(challan_no="").count() == 1
    assert InventoryBalance.objects.get(warehouse=store.office.warehouse, item=store.item).on_hand == D(90)


def test_two_different_documents_confirmed_together_get_two_different_challan_numbers(org):
    """4.2 (audit 4): the number series hands out one number to each, never the same one twice."""
    store = build_store(org)
    world = World(org, store)
    world.stock(100)
    world.incharge_off()
    world.set("br.otp.direct_out_enabled", False)
    ids = []
    for _ in range(2):
        pk = send(world.sk, "post", URL, world.body(5)).json()["id"]
        send(world.sk, "post", f"{URL}{pk}/submit/")
        ids.append(pk)
    outcomes: list[str] = []
    barrier = threading.Barrier(2)

    def confirm(pk: str) -> None:
        try:
            barrier.wait(timeout=20)
            services_out.confirm(world.keeper, org, uuid.UUID(pk))
            outcomes.append("posted")
        except Exception as error:
            outcomes.append(type(error).__name__)
        finally:
            connection.close()

    threads = [threading.Thread(target=confirm, args=(pk,)) for pk in ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert outcomes == ["posted", "posted"], outcomes
    numbers = list(BrIssueInfo.objects.exclude(challan_no="").values_list("challan_no", flat=True))
    assert len(numbers) == 2 and len(set(numbers)) == 2, numbers
    assert InventoryBalance.objects.get(warehouse=store.office.warehouse, item=store.item).on_hand == D(90)
