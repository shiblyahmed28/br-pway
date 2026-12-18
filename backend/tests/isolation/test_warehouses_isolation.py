"""Warehouses and locations through the isolation rules (invariant 11): another organization's rows are 404."""

import pytest
from django.urls import reverse

from apps.warehouses import services as wh
from tests.isolation.harness import assert_isolated

pytestmark = pytest.mark.django_db


def _owner(two_orgs, org):
    return two_orgs.a.user if org == two_orgs.a.organization else two_orgs.b.user


def _warehouse(two_orgs, org):
    return wh.create_warehouse(_owner(two_orgs, org), org, {"code": "WH-A", "name_en": "Store A"})


def test_warehouses_are_isolated(two_orgs):
    assert_isolated(
        two_orgs,
        make_object=lambda org: _warehouse(two_orgs, org),
        detail_url=lambda obj: reverse("warehouse-detail", kwargs={"pk": obj.pk}),
        list_url=reverse("warehouse-list"),
    )


def test_locations_are_isolated(two_orgs):
    def make(org):
        return wh.create_location(_owner(two_orgs, org), _warehouse(two_orgs, org), {"code": "A"})

    assert_isolated(
        two_orgs,
        make_object=make,
        detail_url=lambda obj: reverse("location-detail", kwargs={"pk": obj.pk}),
        list_url=reverse("location-list"),
    )


def test_the_tree_and_the_levels_never_cross_organizations(two_orgs):
    mine, theirs = _warehouse(two_orgs, two_orgs.a.organization), _warehouse(two_orgs, two_orgs.b.organization)
    client = two_orgs.a.client
    assert client.get(reverse("warehouse-locations", kwargs={"pk": mine.pk})).status_code == 200
    assert client.get(reverse("warehouse-locations", kwargs={"pk": theirs.pk})).status_code == 404
    assert client.get(reverse("location-levels"), {"warehouse": str(theirs.pk)}).status_code == 404
    wh.set_levels(two_orgs.b.user, two_orgs.b.organization, None, [{"name_en": "Secret"}])
    assert [r["name_en"] for r in client.get(reverse("location-levels")).json()] == [
        "Zone", "Aisle", "Rack", "Shelf", "Bin"
    ]  # fmt: skip


def test_system_locations_and_codes_do_not_collide_across_organizations(two_orgs):
    one, two = _warehouse(two_orgs, two_orgs.a.organization), _warehouse(two_orgs, two_orgs.b.organization)
    assert one.code == two.code and one.pk != two.pk  # the same code in two organizations is fine
    from apps.warehouses.models import Location

    assert Location.objects.filter(warehouse=one).count() == Location.objects.filter(warehouse=two).count() == 4
