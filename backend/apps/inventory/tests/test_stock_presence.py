"""A warehouse or location that still holds stock cannot be deactivated (the TBD `FUTURE(5.1)` of 4.1)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.inventory.models import InventoryBalance
from apps.inventory.presence import DatabaseStockPresence
from apps.warehouses import services as wh
from apps.warehouses.models import OperationalStatus
from core.common.exceptions import ConflictError

pytestmark = pytest.mark.django_db


@pytest.fixture
def stocked(posted):
    return InventoryBalance.objects.get()


def empty(balance: InventoryBalance) -> None:
    InventoryBalance.objects.filter(pk=balance.pk).update(on_hand=Decimal("0"), reserved=Decimal("0"))


def test_a_warehouse_with_stock_cannot_be_deactivated(actor, warehouse, stocked):
    with pytest.raises(ConflictError) as raised:
        wh.set_warehouse_status(actor, warehouse, OperationalStatus.INACTIVE)
    assert raised.value.code == "has_stock" and raised.value.message_bn
    warehouse.refresh_from_db()
    assert warehouse.status == OperationalStatus.ACTIVE and warehouse.is_active


def test_it_can_once_the_stock_is_gone(actor, warehouse, stocked):
    empty(stocked)
    assert wh.set_warehouse_status(actor, warehouse, OperationalStatus.INACTIVE).status == "INACTIVE"


def test_other_statuses_are_not_blocked_by_stock(actor, warehouse, stocked):
    assert wh.set_warehouse_status(actor, warehouse, OperationalStatus.MAINTENANCE).status == "MAINTENANCE"
    assert wh.set_warehouse_status(actor, warehouse, OperationalStatus.BLOCKED).status == "BLOCKED"


def test_negative_stock_also_counts_as_holding_stock(actor, warehouse, stocked):
    InventoryBalance.objects.filter(pk=stocked.pk).update(on_hand=Decimal("-2"), allow_negative=True)
    with pytest.raises(ConflictError, match="holds stock"):
        wh.set_warehouse_status(actor, warehouse, OperationalStatus.INACTIVE)


def test_stock_in_another_warehouse_does_not_block(actor, make_warehouse, stocked):
    other = make_warehouse("WH-B")
    assert wh.set_warehouse_status(actor, other, OperationalStatus.INACTIVE).status == "INACTIVE"


def test_a_location_with_stock_cannot_be_deactivated(actor, location, stocked):
    with pytest.raises(ConflictError) as raised:
        wh.set_location_status(actor, location, OperationalStatus.INACTIVE)
    assert raised.value.code == "has_stock"
    empty(stocked)
    assert wh.set_location_status(actor, location, OperationalStatus.INACTIVE).status == "INACTIVE"


def test_the_api_answers_409_has_stock_and_nothing_changes(two_orgs, warehouse, location, stocked):
    client = two_orgs.a.client
    res = client.delete(reverse("warehouse-detail", kwargs={"pk": warehouse.pk}))
    assert res.status_code == 409 and res.json()["error"]["code"] == "has_stock"
    res = client.patch(reverse("warehouse-detail", kwargs={"pk": warehouse.pk}), {"status": "INACTIVE"}, format="json")
    assert res.status_code == 409
    res = client.delete(reverse("location-detail", kwargs={"pk": location.pk}))
    assert res.status_code == 409 and res.json()["error"]["code"] == "has_stock"
    empty(stocked)
    assert client.delete(reverse("location-detail", kwargs={"pk": location.pk})).status_code == 200
    assert client.delete(reverse("warehouse-detail", kwargs={"pk": warehouse.pk})).status_code == 200


def test_another_organizations_stock_never_blocks(two_orgs, stocked):
    other_org = two_orgs.b.organization
    other = wh.create_warehouse(two_orgs.b.user, other_org, {"code": "WH-A", "name_en": "Theirs"})
    presence = DatabaseStockPresence()
    assert presence.warehouse_holds_stock(stocked.organization_id, stocked.warehouse_id) is True
    assert presence.warehouse_holds_stock(other_org.pk, stocked.warehouse_id) is False  # wrong organization: nothing
    assert presence.warehouse_holds_stock(other_org.pk, other.pk) is False
