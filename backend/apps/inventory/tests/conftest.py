"""Fixtures for the ledger tests. There is no posting service yet (5.2), so the tests build a "posted" transaction by
hand, the way the service will: a DRAFT with lines, then the one step to POSTED, then its movements and balance."""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.utils import timezone

from apps.inventory.models import (
    InventoryBalance,
    InventoryMovement,
    InventoryTransaction,
    TransactionLine,
    TransactionState,
)
from apps.inventory.services import defaults
from apps.warehouses import services as wh


@pytest.fixture
def actor(two_orgs):
    return two_orgs.a.user


@pytest.fixture
def org(two_orgs):
    return two_orgs.a.organization


@pytest.fixture
def statuses(org):
    defaults.ensure_defaults(org)
    from apps.inventory import selectors

    return {s.code: s for s in selectors.statuses(org)}


@pytest.fixture
def make_warehouse(actor, org):
    def build(code: str = "WH-A"):
        return wh.create_warehouse(actor, org, {"code": code, "name_en": f"Store {code}"})

    return build


@pytest.fixture
def warehouse(make_warehouse):
    return make_warehouse()


@pytest.fixture
def location(actor, warehouse):
    return wh.create_location(actor, warehouse, {"code": "Z1"})


@pytest.fixture
def uom(actor, org):
    from apps.masterdata import services as md

    return md.create_uom(actor, org, {"code": "EACH", "name_en": "Each", "uom_class": "COUNT"})


@pytest.fixture
def item(actor, org, uom):
    from apps.masterdata import services as md

    kind = md.create_item_type(actor, org, {"code": "CONSUMABLE", "name_en": "Consumable", "default_uom": uom.pk})
    category = md.create_category(actor, org, {"code": "CAT", "name_en": "Category", "sku_prefix": "TST"})
    return md.create_item(actor, org, {"name_en": "Paper", "category": category.pk, "item_type": kind.pk})


@pytest.fixture
def make_draft(org, warehouse, location, item, uom, statuses):
    """A DRAFT receipt of 5 pieces at 10.00 each."""

    def build(number: str = "RCV-2026-000001", **extra) -> InventoryTransaction:
        txn = InventoryTransaction.objects.create(
            organization=org, number=number, txn_type=extra.pop("txn_type", "RECEIPT"), warehouse=warehouse, **extra
        )
        TransactionLine.objects.create(
            organization=org,
            txn=txn,
            line_no=1,
            item=item,
            to_location=location,
            to_status=statuses["AVAILABLE"],
            qty=Decimal("5"),
            uom=uom,
            base_qty=Decimal("5"),
            unit_cost=Decimal("10"),
        )
        return txn

    return build


@pytest.fixture
def post(org, warehouse, location, item, statuses, actor):
    """What `post_transaction()` will do for the draft built above: POSTED, one movement, one balance."""

    def run(txn: InventoryTransaction) -> InventoryTransaction:
        txn.state = TransactionState.POSTED
        txn.posted_at = timezone.now()
        txn.posted_by = actor
        txn.total_value = Decimal("50")
        txn.save()
        line = txn.lines.get()
        InventoryMovement.objects.create(
            organization=org,
            txn=txn,
            line=line,
            item=item,
            warehouse=warehouse,
            location=location,
            status=statuses["AVAILABLE"],
            qty_delta=Decimal("5"),
            value_delta=Decimal("50"),
            unit_cost=Decimal("10"),
            balance_after=Decimal("5"),
            posted_at=txn.posted_at,
            posted_by=actor,
        )
        InventoryBalance.objects.create(
            organization=org,
            warehouse=warehouse,
            location=location,
            item=item,
            status=statuses["AVAILABLE"],
            on_hand=Decimal("5"),
            value=Decimal("50"),
            last_movement_at=txn.posted_at,
        )
        return txn

    return run


@pytest.fixture
def posted(make_draft, post):
    return post(make_draft())
