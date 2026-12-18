"""Two people changing the same warehouse tree at once (4.1). Each worker has its own connection and transaction."""

from __future__ import annotations

import threading

import pytest
from django.db import connection

from apps.warehouses import services as wh
from apps.warehouses.models import Location
from core.common.exceptions import ApiError
from core.organizations.tests.factories import make_member, make_org

pytestmark = pytest.mark.django_db(transaction=True)


def run_together(*calls):
    """Run each callable in its own thread, started together. Returns (results, errors) in the order given."""
    barrier = threading.Barrier(len(calls))
    results: list = [None] * len(calls)
    errors: list = [None] * len(calls)

    def work(index: int, call) -> None:
        try:
            barrier.wait(timeout=30)
            results[index] = call()
        except BaseException as exc:  # reported to the test
            errors[index] = exc
        finally:
            connection.close()

    threads = [threading.Thread(target=work, args=(i, c)) for i, c in enumerate(calls)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return results, errors


def test_two_opposite_moves_never_make_a_loop(user_factory):
    owner = user_factory(username="owner", is_super_admin=True)
    organization = make_org("ORG-C")
    make_member(owner, organization)
    warehouse = wh.create_warehouse(owner, organization, {"code": "WH-A", "name_en": "Store"})
    a = wh.create_location(owner, warehouse, {"code": "A"})
    b = wh.create_location(owner, warehouse, {"code": "B"})

    _, errors = run_together(
        lambda: wh.move_location(owner, a, b.pk),  # A under B
        lambda: wh.move_location(owner, b, a.pk),  # B under A
    )

    failed = [e for e in errors if e is not None]
    assert len(failed) == 1 and isinstance(failed[0], ApiError), errors  # exactly one lost, cleanly (a cycle)
    assert failed[0].details[0]["code"] == "cycle"
    rows = {r.code: r for r in Location.objects.filter(warehouse=warehouse).exclude(system_type__gt="")}
    assert (rows["A"].parent_id is None) != (rows["B"].parent_id is None)  # one is still the root
    root = rows["A"] if rows["A"].parent_id is None else rows["B"]
    child = rows["B"] if root is rows["A"] else rows["A"]
    assert child.parent_id == root.pk and child.full_code == f"{root.code}-{child.code}"


def test_two_creations_of_the_same_code_make_one_row_and_one_conflict(user_factory):
    owner = user_factory(username="owner2", is_super_admin=True)
    organization = make_org("ORG-D")
    make_member(owner, organization)
    warehouse = wh.create_warehouse(owner, organization, {"code": "WH-A", "name_en": "Store"})

    _, errors = run_together(*[lambda: wh.create_location(owner, warehouse, {"code": "A"}) for _ in range(4)])

    failed = [e for e in errors if e is not None]
    assert len(failed) == 3 and all(getattr(e, "code", "") == "duplicate_code" for e in failed), errors
    assert Location.objects.filter(warehouse=warehouse, full_code="A").count() == 1


def test_a_bulk_call_and_a_single_create_of_the_same_code(user_factory):
    owner = user_factory(username="owner3", is_super_admin=True)
    organization = make_org("ORG-E")
    make_member(owner, organization)
    warehouse = wh.create_warehouse(owner, organization, {"code": "WH-A", "name_en": "Store"})

    _, errors = run_together(
        lambda: wh.bulk_create_locations(
            owner, warehouse, parent_id=None, levels=[{"prefix": "R", "start": 1, "end": 20}]
        ),
        lambda: wh.create_location(owner, warehouse, {"code": "R7"}),
    )

    assert sum(e is not None for e in errors) <= 1
    assert Location.objects.filter(warehouse=warehouse, full_code="R7").count() == 1  # never two
    if errors[0] is not None:  # the bulk lost: all or nothing
        assert not Location.objects.filter(warehouse=warehouse, code__regex=r"^R(1|2|20)$").exists()
