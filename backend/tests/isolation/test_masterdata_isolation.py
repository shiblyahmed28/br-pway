"""Master data through the isolation rules (invariant 11): another organization's rows are 404 and never listed."""

import pytest
from django.urls import reverse

from apps.masterdata import services as md
from tests.isolation.harness import assert_isolated

pytestmark = pytest.mark.django_db


def _owner(two_orgs, org):
    return two_orgs.a.user if org == two_orgs.a.organization else two_orgs.b.user


def _units(two_orgs, org):
    owner = _owner(two_orgs, org)
    return (
        md.create_uom(owner, org, {"code": "BOX", "name_en": "Box", "uom_class": "COUNT"}),
        md.create_uom(owner, org, {"code": "PCS", "name_en": "Piece", "uom_class": "COUNT"}),
    )


MAKERS = {
    "uom": lambda two_orgs, org: _units(two_orgs, org)[0],
    "uom-conversion": lambda two_orgs, org: md.create_conversion(
        _owner(two_orgs, org),
        org,
        {"from_uom": _units(two_orgs, org)[0].pk, "to_uom": _units(two_orgs, org)[1].pk, "factor": 12},
    ),
    "category": lambda two_orgs, org: md.create_category(_owner(two_orgs, org), org, {"code": "A", "name_en": "A"}),
    "item-type": lambda two_orgs, org: md.create_item_type(_owner(two_orgs, org), org, {"code": "A", "name_en": "A"}),
    "brand": lambda two_orgs, org: md.create_brand(_owner(two_orgs, org), org, {"code": "A", "name_en": "A"}),
    "manufacturer": lambda two_orgs, org: md.create_manufacturer(
        _owner(two_orgs, org), org, {"code": "A", "name_en": "A"}
    ),
}


@pytest.mark.parametrize("name", sorted(MAKERS))
def test_masters_are_isolated(two_orgs, name):
    def make(org):
        if name == "uom-conversion":  # needs its two units created once per organization
            owner = _owner(two_orgs, org)
            box = md.create_uom(owner, org, {"code": "BOX", "name_en": "Box", "uom_class": "COUNT"})
            pcs = md.create_uom(owner, org, {"code": "PCS", "name_en": "Piece", "uom_class": "COUNT"})
            return md.create_conversion(owner, org, {"from_uom": box.pk, "to_uom": pcs.pk, "factor": 12})
        return MAKERS[name](two_orgs, org)

    assert_isolated(
        two_orgs,
        make_object=make,
        detail_url=lambda obj: reverse(f"{name}-detail", kwargs={"pk": obj.pk}),
        list_url=reverse(f"{name}-list"),
    )
