"""5.1: two orders made at the same moment never take the same spare stock. In its own module because it commits for
real (the database is emptied after it)."""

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

from apps.br_org import services as org_services
from apps.br_transfer import services
from apps.br_transfer.models import TransferOrderInfo
from apps.br_transfer.tests.test_transfer import Lab
from core.accounts.adapters.keycloak_admin import MockKeycloakAdmin
from core.accounts.models import User

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def org(transactional_db):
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


def test_two_parallel_orders_never_take_the_same_spare_stock(org):
    lab = Lab(org)
    lab.lkm.receive(500)
    lab.reorder(300)  # spare 200
    request = lab.request(400)
    line = uuid.UUID(request["lines"][0]["id"])
    outcomes: list[str] = []
    barrier = threading.Barrier(2)

    def place() -> None:
        try:
            barrier.wait(timeout=20)
            services.order(lab.aen, org, line, {"source": "SSAE/WAY-LKM", "qty": D(150)})
            outcomes.append("ordered")
        except Exception as error:
            outcomes.append(type(error).__name__)
        finally:
            connection.close()

    threads = [threading.Thread(target=place) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert sorted(outcomes) == ["UnprocessableError", "ordered"], outcomes  # 150 + 150 is more than the spare 200
    assert TransferOrderInfo.objects.count() == 1
