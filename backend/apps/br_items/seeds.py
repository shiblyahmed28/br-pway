"""BR masters: pools, grades and units are configuration, not demo data. The step is idempotent and records nothing,
so `seed_br_demo --reset` leaves them in place."""

import logging

from apps.br_org import services as org_services
from apps.br_org.seeding import SeedContext, br_seed
from core.accounts.models import User
from core.common.exceptions import NotFoundError

from . import services, services_cleanup

logger = logging.getLogger(__name__)


@br_seed(order=15, name="item_masters")
def seed_item_masters(ctx: SeedContext) -> None:
    actor = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
    if actor is None:
        raise NotFoundError()
    made = services.ensure_masters(actor, org_services.br_organization())
    ctx.result.created += sum(made.values())


logger = logging.getLogger(__name__)


@br_seed(order=16, name="items_clean")
def seed_items_clean(ctx: SeedContext) -> None:
    """The clean pilot item list (`fixtures/items_clean.json`, made by `export_clean_items`). The fixture says whether
    BR has approved the mapping; until then these are the rules' suggestion. Items found by Bangla name stay."""
    import json
    from pathlib import Path

    from django.conf import settings

    if not getattr(settings, "BR_SEED_ITEMS", True):  # the tests seed the organogram only
        return
    actor = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
    if actor is None:
        raise NotFoundError()
    organization = org_services.br_organization()
    data = json.loads((Path(__file__).parent / "fixtures" / "items_clean.json").read_text(encoding="utf-8"))
    if data.get("approved") is False:
        logger.warning("items_clean: the item list is not approved by BR; seeding it for the demo only")
    for item in services_cleanup.import_fixture(actor, organization, data, demo=True):
        ctx.record(item)
        ctx.result.created += 1
    ctx.result.existing += len(data["items"]) - ctx.result.created


# (office key, quantity per item, reorder level per item). Cumilla runs short on purpose so the transfer finder has a
# story: Laksam and Feni hold spare stock above their reorder level.
DEMO_STOCK = (("SSAE/WAY-CML", 40, 300), ("SSAE/WAY-LKM", 5000, 1000), ("SSAE/WAY-FNI", 2500, 800))
DEMO_STOCK_ITEMS = 6
DEMO_SANCTION = 6000


@br_seed(order=80, name="demo_stock")
def seed_demo_stock(ctx: SeedContext) -> None:
    """Opening stock at three stores for the demo, posted through core's posting service (a receipt per line, keyed so a
    second run posts nothing). Stock is never deleted: `--reset` leaves it, because the ledger is append-only."""
    from decimal import Decimal

    from apps.br_org.models import Office
    from apps.inventory.models import InventoryTransaction, ItemPool, StockGrade, StockPool
    from apps.inventory.selectors import statuses
    from apps.inventory.services.posting import PostingLine, PostingRequest, post_transaction
    from apps.masterdata.models import Item
    from apps.warehouses.models import Location, SystemLocation

    from .models import BrItemProfile, ReorderLevel

    organization = org_services.br_organization()
    actor = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
    pool = StockPool.objects.filter(organization=organization, code="IMP").first()
    grade = StockGrade.objects.filter(organization=organization, code="NEW").first()
    if actor is None or pool is None or grade is None:
        return  # the item list or masters are not seeded (the tests seed the organogram only)
    items = []
    for item in (
        Item.objects.filter(organization=organization, code__startswith="PW-")
        .exclude(name_en__startswith="E2E")
        .select_related("base_uom")
        .order_by("code")
    ):
        held = set(ItemPool.objects.filter(item=item).values_list("pool_id", flat=True))
        if not held or pool.pk in held:  # the item may sit in the Imprest pool
            items.append(item)
        if len(items) == DEMO_STOCK_ITEMS:
            break
    if not items:
        return
    available = {s.code: s for s in statuses(organization)}.get("AVAILABLE")
    if available is None:
        return
    # A demo sanction (the B.R.E/1730 "approved stock" column) above the largest demo level; BR's real figures come in
    # through the item screen or the Excel import (D-BR-071).
    BrItemProfile.objects.filter(item__in=items, sanction_scale_default__isnull=True).update(
        sanction_scale_default=Decimal(DEMO_SANCTION)
    )
    for key, qty, level in DEMO_STOCK:
        office = Office.objects.filter(organization=organization, key=key, warehouse__isnull=False).first()
        place = (
            Location.objects.filter(warehouse_id=office.warehouse_id, system_type=SystemLocation.RECEIVING).first()
            if office
            else None
        )
        if office is None or place is None:
            continue
        for item in items:
            ReorderLevel.objects.get_or_create(
                organization=organization, item=item, pool=pool, office=office,
                defaults={"level": Decimal(level), "created_by": actor, "updated_by": actor},
            )  # fmt: skip
            stock_key = f"br-demo-stock-{key}-{item.code}"
            if InventoryTransaction.objects.filter(organization=organization, idempotency_key=stock_key).exists():
                ctx.result.existing += 1  # seeded before, perhaps into another place: never twice
                continue
            line = PostingLine(
                item_id=item.pk, qty=Decimal(qty), uom_id=item.base_uom_id, from_location_id=None,
                to_location_id=place.pk, from_status_id=None, to_status_id=available.pk, pool_id=pool.pk, grade_id=grade.pk,  # noqa: E501
            )  # fmt: skip
            post_transaction(
                PostingRequest(
                    organization=organization, txn_type="RECEIPT", lines=(line,), warehouse_id=office.warehouse_id
                ),
                actor,
                stock_key,
            )
            ctx.result.created += 1
