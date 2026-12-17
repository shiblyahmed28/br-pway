"""The demo seeder: both organizations get units, conversions, categories and item types; a second run adds nothing."""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.core.management import call_command

from apps.masterdata import services as md
from apps.masterdata.models import UOM, Category, ItemType, UOMConversion
from core.organizations.models import Organization

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo():
    call_command("seed_demo", "--only", "organizations")
    call_command("seed_demo", "--only", "masterdata")
    return Organization.objects.get(code="SPECTRUM-DEMO")


def test_the_demo_units_and_the_box_of_twelve(demo):
    codes = set(UOM.objects.filter(organization=demo).values_list("code", flat=True))
    assert codes == {"PCS", "BOX", "KG", "G", "L", "ML", "M", "CM", "SET", "PAIR", "REAM", "DOZEN", "ROLL"}
    box, pcs = (UOM.objects.get(organization=demo, code=c) for c in ("BOX", "PCS"))
    assert md.convert(Decimal("2"), box, pcs) == Decimal("24.000000")
    assert UOM.objects.get(organization=demo, code="PCS").name_bn == "পিস"


def test_the_category_tree_and_the_types(demo):
    paper = Category.objects.get(organization=demo, code="PAPER")
    stationery = Category.objects.get(organization=demo, code="STATIONERY")
    assert paper.parent_id == stationery.pk and paper.path == f"{stationery.path}{paper.pk}/" and paper.depth == 2
    assert set(ItemType.objects.filter(organization=demo).values_list("code", flat=True)) == {
        "CONSUMABLE", "ASSET", "SPARE",
    }  # fmt: skip


def test_the_second_run_adds_nothing_and_both_organizations_are_seeded(demo):
    before = (UOM.objects.count(), UOMConversion.objects.count(), Category.objects.count(), ItemType.objects.count())
    call_command("seed_demo", "--only", "masterdata")
    assert before == (
        UOM.objects.count(),
        UOMConversion.objects.count(),
        Category.objects.count(),
        ItemType.objects.count(),
    )
    assert UOM.objects.filter(organization__code="DEMO-2").count() == 13


def test_reset_removes_what_the_seeder_made(demo):
    from core.common.seeding import SeedContext, seeders

    (masterdata,) = seeders("masterdata")
    assert masterdata.reset is not None and masterdata.reset(SeedContext(profile="demo")) > 0
    assert not (UOM.objects.exists() or Category.objects.exists() or ItemType.objects.exists())
    call_command("seed_demo", "--only", "masterdata")  # and it can be seeded again
    assert UOM.objects.filter(organization=demo).count() == 13
