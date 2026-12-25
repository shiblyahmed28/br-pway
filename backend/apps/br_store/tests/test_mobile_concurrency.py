"""Phase 9: two presses that arrive at the same moment. In its own module because it commits for real."""

from __future__ import annotations

import threading
import uuid

import pytest
from django.db import connection
from django.utils import timezone

from apps.br_org.models import Office
from apps.br_store import services_req, services_return_request
from apps.br_store.models import BrReqInfo, BrReqIssue, BrReturnRequest
from apps.br_store.tests.test_direct_out import CML
from apps.br_store.tests.test_direct_out_concurrency import org  # noqa: F401
from apps.br_store.tests.test_requisitions import approved, body, step, w  # noqa: F401

pytestmark = pytest.mark.django_db(transaction=True)


def together(*jobs):
    """Run the jobs at the same moment, each on its own connection. Returns what each gave back, or its error's name."""
    outcomes = []
    barrier = threading.Barrier(len(jobs))

    def run(job):
        try:
            barrier.wait(timeout=20)
            outcomes.append(str(job().pk))
        except Exception as error:
            outcomes.append(type(error).__name__)
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=(job,)) for job in jobs]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return outcomes


def test_the_same_send_twice_at_once_makes_one_requisition(org, w):  # noqa: F811
    office = Office.objects.get(organization=org, key=CML)

    def press():
        return services_req.send_new(w.req, org, office, body(w), "same")

    outcomes = together(press, press)
    assert outcomes[0] == outcomes[1] and BrReqInfo.objects.count() == 1, outcomes


def test_two_returns_at_once_never_ask_back_more_than_was_collected(org, w):  # noqa: F811
    pk = approved(w)
    assert step(w.sk, pk, "issue").status_code == 200
    BrReqIssue.objects.filter(requisition=pk).update(ready_at=timezone.now(), collected_at=timezone.now())

    def ask(key):
        return lambda: services_return_request.ask(w.req, org, uuid.UUID(pk), 1, "7", "", key)

    outcomes = together(ask("a"), ask("b"))  # 12 were collected: only one of the two fits
    assert outcomes.count("ValidationFailed") == 1 and BrReturnRequest.objects.count() == 1, outcomes


def test_the_same_return_twice_at_once_is_one_request(org, w):  # noqa: F811
    pk = approved(w)
    assert step(w.sk, pk, "issue").status_code == 200
    BrReqIssue.objects.filter(requisition=pk).update(ready_at=timezone.now(), collected_at=timezone.now())

    def ask():
        return services_return_request.ask(w.req, org, uuid.UUID(pk), 1, "3", "", "same")

    outcomes = together(ask, ask)
    assert outcomes[0] == outcomes[1] and BrReturnRequest.objects.count() == 1, outcomes
