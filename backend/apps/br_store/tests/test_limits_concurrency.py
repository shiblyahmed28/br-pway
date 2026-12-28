"""13.2: two papers for one person sent at the same moment do not both take what is left of the month. In its own module
because it commits for real (the database is emptied after it)."""

from __future__ import annotations

import threading
import uuid

import pytest
from django.db import connection

from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import send
from apps.br_store import services_out, services_req
from apps.br_store.models import BrIssueInfo
from apps.br_store.tests.test_direct_out import URL, World
from apps.br_store.tests.test_direct_out_concurrency import org  # noqa: F401
from apps.workflow.models import Requisition

pytestmark = pytest.mark.django_db(transaction=True)


def together(*jobs):
    """Run each job in its own connection, all let go at the same moment."""
    barrier, errors = threading.Barrier(len(jobs)), []

    def run(job):
        try:
            barrier.wait(timeout=20)
            job()
        except Exception as error:
            errors.append(repr(error))
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=(job,)) for job in jobs]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert errors == []


def test_two_stock_outs_at_once_share_what_is_left_of_the_month(org):  # noqa: F811
    world = World(org, build_store(org))
    world.stock(1000)
    world.incharge_off()
    world.limit(100, 150)
    ids = [uuid.UUID(send(world.sk, "post", URL, world.body(100)).json()["id"]) for _ in range(4)]
    together(*(lambda pk=pk: services_out.submit(world.keeper, org, pk) for pk in ids))
    stages = sorted(BrIssueInfo.objects.values_list("stage", flat=True))
    assert stages == ["READY", "WAITING_TIER", "WAITING_TIER", "WAITING_TIER"]


def test_a_requisition_and_a_stock_out_at_once_share_it_too(org):  # noqa: F811
    from apps.br_store.tests.test_requisitions import make

    world = World(org, build_store(org))
    world.stock(1000)
    world.incharge_off()
    world.limit(100, 150)
    asked = make(world, client=world.sk, qty="100", via="OFFICE", requester=str(world.man.pk))["id"]
    services_req.submit(world.keeper, org, uuid.UUID(asked))
    out = uuid.UUID(send(world.sk, "post", URL, world.body(100)).json()["id"])
    together(
        lambda: services_req.approve(world.incharge, org, uuid.UUID(asked)),
        lambda: services_out.submit(world.keeper, org, out),
    )
    state = Requisition.objects.get(pk=asked).state
    stage = BrIssueInfo.objects.get(document_id=out).stage
    assert (state, stage) in (("APPROVED", "WAITING_TIER"), ("PENDING_APPROVAL", "READY"))
