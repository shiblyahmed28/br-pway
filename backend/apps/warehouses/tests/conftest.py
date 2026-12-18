"""Helpers for the warehouses tests. `two_orgs.a.user` holds every permission organization-wide."""

from __future__ import annotations

import pytest

from apps.warehouses import services as wh
from apps.warehouses.models import Location, Warehouse


@pytest.fixture
def actor(two_orgs):
    return two_orgs.a.user


@pytest.fixture
def org(two_orgs):
    return two_orgs.a.organization


@pytest.fixture
def make_unit(org):
    from core.organizations.models import OrgUnit

    def build(code: str = "STORES", name: str = "Stores", organization=None, **extra) -> OrgUnit:
        return OrgUnit.objects.create(
            organization=organization or org, code=code, name_en=name, type=extra.pop("type", "DEPOT"), **extra
        )

    return build


@pytest.fixture
def make_warehouse(actor, org):
    def build(code: str = "WH-A", organization=None, owner=None, **extra) -> Warehouse:
        body = {"code": code, "name_en": f"Warehouse {code}", **extra}
        return wh.create_warehouse(owner or actor, organization or org, body)

    return build


@pytest.fixture
def warehouse(make_warehouse):
    return make_warehouse()


@pytest.fixture
def make_location(actor):
    def build(warehouse: Warehouse, code: str = "Z1", parent: Location | None = None, owner=None, **extra) -> Location:
        return wh.create_location(
            owner or actor, warehouse, {"code": code, "parent": parent.pk if parent else None, **extra}
        )

    return build
