"""Helpers for the master data tests. `two_orgs.a.user` holds every permission organization-wide."""

from __future__ import annotations

import pytest

from apps.masterdata import services as md
from apps.masterdata.models import UOM


@pytest.fixture
def actor(two_orgs):
    return two_orgs.a.user


@pytest.fixture
def org(two_orgs):
    return two_orgs.a.organization


@pytest.fixture
def make_uom(actor, org):
    def build(code: str, uom_class: str = "COUNT", organization=None, **extra) -> UOM:
        return md.create_uom(
            actor, organization or org, {"code": code, "name_en": code.title(), "uom_class": uom_class, **extra}
        )

    return build
