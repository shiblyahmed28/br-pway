"""5.1: two orders made at the same moment never take the same spare stock. 13.6 (CO-215): an order and a stock out
never promise the same piece. In its own module because it commits for real (the database is emptied after it)."""

from __future__ import annotations

import os
import threading
import uuid
from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command
from django.db import connection
from django.test.utils import override_settings

from apps.br_org import services as org_services
from apps.br_store import services_out
from apps.br_store.models import WorkType
from apps.br_store.tests.test_direct_out import World
from apps.br_transfer import services
from apps.br_transfer.models import TransferOrderInfo
from apps.br_transfer.tests.test_transfer import Lab
from apps.inventory.models import InventoryBalance
from core.accounts.models import User

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def org(transactional_db):
    User.objects.create(external_id="sub-seed-super", username="seed-super", is_super_admin=True)
    with (
        override_settings(BR_DEMO_MODE=True, BR_SEED_ITEMS=False),
        mock.patch.dict(os.environ, {"SEED_DEMO_PASSWORD": "Demo@BR-12345"}),
    ):
        call_command("seed_br_demo", stdout=StringIO())
    return org_services.br_organization()


def test_two_parallel_orders_never_take_the_same_spare_stock(org):
    lab = Lab(org)
    lab.lkm.receive(500)
    lab.reorder(300)  # spare 200
    request = lab.request(400)
    data = {"source": "SSAE/WAY-LKM", "lines": [{"request_line": request["lines"][0]["id"], "qty": "150"}]}
    outcomes: list[str] = []
    barrier = threading.Barrier(2)

    def place() -> None:
        try:
            barrier.wait(timeout=20)
            services.order(lab.aen, org, uuid.UUID(request["id"]), data)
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


def test_an_order_and_a_stock_out_never_promise_the_last_pieces_twice(org):
    lab = Lab(org)
    lab.lkm.receive(100)
    paper = World.__new__(World)  # only its body: its people are those of Lab
    paper.store, paper.man = lab.lkm, lab.man
    paper.work = WorkType.objects.filter(organization=org, is_active=True).latest("created_at")
    request = lab.request(100)
    data = {"source": "SSAE/WAY-LKM", "lines": [{"request_line": request["lines"][0]["id"], "qty": "100"}]}
    outcomes: list[str] = []
    barrier = threading.Barrier(2)

    def run(what, make) -> None:
        try:
            barrier.wait(timeout=20)
            make()
            outcomes.append(what)
        except Exception as error:
            outcomes.append(type(error).__name__)
        finally:
            connection.close()

    jobs = {
        "ordered": lambda: services.order(lab.aen, org, uuid.UUID(request["id"]), data),
        "held": lambda: services_out.create_direct_out(lab.sk_lkm, org, lab.lkm.office, paper.body(100)),
    }
    threads = [threading.Thread(target=run, args=job) for job in jobs.items()]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert len(set(outcomes) & set(jobs)) == 1 and len(outcomes) == 2, outcomes  # one of them, never both
    held = InventoryBalance.objects.get(warehouse=lab.lkm.office.warehouse, item=lab.lkm.item, status__code="AVAILABLE")
    assert held.reserved == held.on_hand == 100
