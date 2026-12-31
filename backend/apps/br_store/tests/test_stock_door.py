"""BUG-203: no route changes the stock of a BR store without passing the BR services. This walks through every URL
pattern of the system, so a route that is added later is checked too."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

import pytest
from django.urls import get_resolver

from apps.br_items.tests.world import build_store
from apps.br_org.models import Office
from apps.br_store.tests.test_direct_out import World
from apps.inventory.models import InventoryBalance, InventoryTransaction, StockReservation
from apps.inventory.services import door, reservations
from apps.inventory.services.documents import drafts, stock_out
from apps.inventory.services.posting import reverse_transaction
from core.common.exceptions import PermissionDeniedError
from core.organizations.tests.fixtures import client_for
from tests.authz.test_role_matrix import _routes

pytestmark = pytest.mark.django_db

WRITES = ("post", "put", "patch", "delete")


def routes() -> list[str]:
    return sorted({route for route, _ in _routes(get_resolver().url_patterns) if route.startswith("api/")})


@pytest.fixture
def w(org: Any) -> World:
    world = World(org, build_store(org))
    world.stock(1000)
    return world


def picture() -> Any:
    """All the stock there is, as numbers."""
    balances = sorted(InventoryBalance.objects.values_list("pk", "on_hand", "reserved"), key=str)
    return balances, InventoryTransaction.objects.count()


def body(w: World) -> dict[str, Any]:
    """One body with whatever any of the endpoints asks for."""
    place = InventoryBalance.objects.filter(item=w.store.item, on_hand__gt=0).select_related("location").first()
    assert place is not None
    store = str(w.store.office.warehouse_id)
    other = str(Office.objects.get(organization=w.store.org, key="SSAE/WAY-LKM").warehouse_id)
    line = {
        "item": str(w.store.item.pk), "qty": "5",
        "location": str(place.location_id), "from_location": str(place.location_id),
        "direction": "OUT",
        "pool": str(place.pool_id), "grade": str(place.grade_id), "unit_cost": "1",
    }  # fmt: skip
    return {
        "warehouse": store, "source_warehouse": store, "destination_warehouse": other, "lines": [line], "reason": "x",
        "reason_code": "COUNT", "holds": [line], "office": w.store.office.key, "purpose": "x", "remarks": "x",
    }  # fmt: skip


def test_only_the_named_routes_are_open() -> None:
    found = [r for r in routes() if door.is_open(r)]
    assert found and all(r.startswith(("api/v1/br/", "api/v1/approvals/")) for r in found)
    assert not door.is_open("") and door.is_open(None)


def test_every_other_route_is_refused_by_the_stock_services(org: Any, w: World) -> None:
    """Whatever a view behind such a route would do: the services it needs refuse the store."""
    place = InventoryBalance.objects.filter(item=w.store.item, on_hand__gt=0).select_related("location").first()
    assert place is not None
    admin = w.store.actor
    warehouse_id = w.store.office.warehouse_id
    posted = InventoryTransaction.objects.filter(warehouse_id=warehouse_id, state="POSTED").first()
    assert posted is not None and warehouse_id is not None
    before = picture()
    hold = reservations.Hold(
        place.location_id, w.store.item.pk, Decimal(5), pool_id=place.pool_id, grade_id=place.grade_id
    )
    tries = (
        lambda: w.store.issue(5),
        lambda: reverse_transaction(posted, admin, "x"),
        lambda: reservations.reserve(admin, org, [hold]),
        lambda: drafts.create(stock_out.KIND, admin, org, warehouse_id, {}, []),
    )
    closed = [r for r in routes() if not door.is_open(r)]
    assert len(closed) > 100
    for route in closed:
        token = door.route_var.set(route)
        try:
            for work in tries:
                with pytest.raises(PermissionDeniedError) as refused:
                    work()
                assert refused.value.code == "br_store_only", route
        finally:
            door.route_var.reset(token)
    assert picture() == before


def test_a_super_admin_calling_every_route_changes_no_stock(org: Any, w: World) -> None:
    """The walk over HTTP, with the strongest account: a waiting stock out, a posted one and an issue ready for its code
    stand there; no call without the code takes a single piece out."""
    waiting = w.create(10)["id"]
    w.go(waiting, "submit")
    posted = InventoryTransaction.objects.filter(warehouse=w.store.office.warehouse, state="POSTED").first()
    assert posted is not None
    client = client_for(w.admin, org)
    given = body(w)
    total = sum(InventoryBalance.objects.values_list("on_hand", flat=True))
    hold = StockReservation.objects.filter(source_doc_id=waiting).get()
    walked = 0
    for route in routes():
        if route.startswith(("api/v1/auth/", "api/v1/sessions", "api/v1/me/sessions")):
            continue  # they would end the session of the walk
        for pk in (waiting, str(posted.pk), str(hold.pk)) if "<uuid:pk>" in route else ("",):
            url = "/" + route.replace("<uuid:pk>", pk)
            if "<" in url:
                url = "/".join(
                    str(uuid.uuid4()) if x.startswith("<uuid") else "x" if "<" in x else x for x in url.split("/")
                )
            for method in WRITES:
                res = getattr(client, method)(
                    url, given, content_type="application/json", headers={"Idempotency-Key": uuid.uuid4().hex}
                )
                assert res.status_code < 500, (method, url, res.content[:300])
                walked += 1
                now = sum(InventoryBalance.objects.values_list("on_hand", flat=True))
                assert now == total, f"{method} {url} -> {res.status_code} changed the stock"
    assert walked > 400


OLDER = [
    ("post", "stock-out/"), ("post", "stock-in/"), ("post", "adjustments/"), ("post", "status-changes/"),
    ("post", "pool-moves/"), ("post", "stock-transfers/"), ("post", "requisitions/"), ("post", "opening-stock/"),
]  # fmt: skip


@pytest.mark.parametrize(("method", "path"), OLDER)
def test_the_older_endpoints_name_the_reason(org: Any, w: World, method: str, path: str) -> None:
    given = body(w)
    client = client_for(w.admin, org)
    res = getattr(client, method)(
        f"/api/v1/{path}", given, content_type="application/json", headers={"Idempotency-Key": uuid.uuid4().hex}
    )
    assert res.status_code == 403 and res.json()["error"]["code"] == "br_store_only", res.content[:300]


def test_a_draft_of_a_stock_out_cannot_be_changed_through_the_older_door(org: Any, w: World) -> None:
    """The BR paper is a stock document underneath: its lines may not be changed after the AEN said yes."""
    pk = w.create(10)["id"]
    w.go(pk, "submit")
    client = client_for(w.admin, org)
    seen = client.get(f"/api/v1/stock-out/{pk}/")
    assert seen.status_code == 200
    head = {"If-Match": seen["ETag"], "Idempotency-Key": uuid.uuid4().hex}
    for method, url in (("patch", ""), ("delete", ""), ("post", "post/")):
        res = getattr(client, method)(
            f"/api/v1/stock-out/{pk}/{url}", {"remarks": "x"}, content_type="application/json",
            headers={**head, "Idempotency-Key": uuid.uuid4().hex},
        )  # fmt: skip
        assert res.status_code == 403 and res.json()["error"]["code"] == "br_store_only", (method, res.content[:200])
    assert w.get(pk)["stage"] == "READY"


def test_an_opening_stock_file_does_not_go_around_the_door(org: Any, w: World) -> None:
    """BUG-218: the request only queues the import; the job runs later, outside any route, and must be refused too."""
    from apps.imports import services as imports
    from apps.imports.models import ImportJob, ImportJobRow

    warehouse, item = w.store.office.warehouse, w.store.item
    assert warehouse is not None
    place = w.store.location.full_code
    row = {"warehouse": warehouse.code, "location": place, "sku": item.code, "qty": "5", "unit_cost": "1"}
    before = picture()
    job = ImportJob.objects.create(
        organization=org, entity="OPENING_STOCK", mode="PER_ROW", file_name="x.xlsx", file_hash="x",
        columns=list(row), row_count=1, created_by=w.admin, updated_by=w.admin,
    )  # fmt: skip
    ImportJobRow.objects.create(job=job, row_number=2, data=row)
    token = door.route_var.set(None)  # as in the worker
    try:
        imports.run_validation(str(job.pk), str(w.admin.pk))
        found = job.rows.get()
        assert [e["code"] for e in found.errors] == ["br_store_only"], found.errors
        ImportJob.objects.filter(pk=job.pk).update(status="COMMITTING")
        imports.run_commit(str(job.pk), str(w.admin.pk))
    finally:
        door.route_var.reset(token)
    assert picture() == before
