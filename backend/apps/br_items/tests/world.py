"""A BR store with stock: the CML store office, its warehouse, the BR masters and an item. Stock is only made by core's
posting service."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from apps.br_items import services
from apps.br_org.models import Office
from apps.inventory import selectors as inventory_selectors
from apps.inventory.models import StockGrade, StockPool
from apps.inventory.services import defaults
from apps.inventory.services.posting import PostingLine, PostingRequest, PostingResult, post_transaction
from apps.masterdata import services as md
from apps.masterdata.models import UOM
from apps.warehouses.models import Location
from core.accounts.models import User


@dataclass
class Store:
    actor: User
    org: Any
    office: Office
    location: Any
    item: Any
    uom: Any
    statuses: dict[str, Any]

    def pool(self, code: str) -> Any:
        return StockPool.objects.for_org(self.org).get(code=code)

    def grade(self, code: str) -> Any:
        return StockGrade.objects.for_org(self.org).get(code=code)

    def line(
        self, qty: Any, pool: str = "IMP", grade: str = "NEW", *, issue: bool = False, item: Any = None
    ) -> PostingLine:
        status = self.statuses["AVAILABLE"].pk
        return PostingLine(
            item_id=(item or self.item).pk,
            qty=Decimal(qty),
            uom_id=self.uom.pk,
            from_location_id=self.location.pk if issue else None,
            to_location_id=None if issue else self.location.pk,
            from_status_id=status if issue else None,
            to_status_id=None if issue else status,
            pool_id=self.pool(pool).pk,
            grade_id=self.grade(grade).pk,
        )

    def post(self, txn_type: str, line: PostingLine) -> PostingResult:
        assert self.office.warehouse_id is not None
        request = PostingRequest(
            organization=self.org, txn_type=txn_type, lines=(line,), warehouse_id=self.office.warehouse_id
        )
        if txn_type == "ISSUE":
            request = PostingRequest(
                organization=self.org, txn_type=txn_type, lines=(line,), warehouse_id=self.office.warehouse_id,
                counterparty_id=md.party_for(self.actor, organization=self.org, actor=self.actor).pk,
            )  # fmt: skip
        return post_transaction(request, self.actor, str(uuid.uuid4()))

    def receive(self, qty: Any, pool: str = "IMP", item: Any = None) -> PostingResult:
        return self.post("RECEIPT", self.line(qty, pool, item=item))

    def issue(self, qty: Any, pool: str = "IMP") -> PostingResult:
        return self.post("ISSUE", self.line(qty, pool, issue=True))


def build_store(org: Any, key: str = "SSAE/WAY-CML", name: str = "Fish plate") -> Store:
    actor = User.objects.filter(is_super_admin=True).first() or User.objects.create(
        external_id="sub-items-boss", username="items-boss", is_super_admin=True
    )
    from core.rbac.tests.helpers import make_member_once

    make_member_once(actor, org)
    defaults.ensure_defaults(org)
    services.ensure_masters(actor, org)
    office = Office.objects.get(organization=org, key=key)
    assert office.warehouse_id is not None
    location = Location.objects.filter(warehouse_id=office.warehouse_id).first()
    kind = md.create_item_type(actor, org, {"code": f"T{uuid.uuid4().hex[:5]}", "name_en": "Type"})
    category = md.create_category(
        actor, org, {"code": f"C{uuid.uuid4().hex[:5]}", "name_en": "Cat", "sku_prefix": "PW"}
    )
    uom = UOM.objects.for_org(org).get(code="NOS")
    item = md.create_item(
        actor, org,
        {"name_en": f"{name} {uuid.uuid4().hex[:4]}", "name_bn": "ফিস প্লেট", "category": category.pk,
         "item_type": kind.pk,
         "base_uom": uom.pk, "purchase_uom": uom.pk, "issue_uom": uom.pk},
    )  # fmt: skip
    return Store(actor, org, office, location, item, uom, {s.code: s for s in inventory_selectors.statuses(org)})
