"""BR masters: pools, grades and units are configuration, not demo data. The step is idempotent and records nothing,
so `seed_br_demo --reset` leaves them in place."""

import logging
from typing import Any

from apps.br_org import services as org_services
from apps.br_org.seeding import SeedContext, br_seed
from apps.masterdata.models import Item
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


# What the browser tests ask for by name; the rest of a short list is filled up group by group.
WANTED = (
    "ইলাস্টিক রেল ক্লিপ ৯০ পাঃ এ", "জি এফ এন লাইনার ৯০ পাঃ এ", "ফিস প্লেট ৭৫ পাঃ এ", "ফিস বোল্টস ৭৫ পাঃ এ",
    "স্লাইড চেয়ার ৯০ পাঃ এ", "কেন্টেভ বিয়ারিং প্লেট ৯০ পাঃ এ",
)  # fmt: skip


def small_list(rows: list[dict[str, Any]], size: int) -> list[dict[str, Any]]:
    """`size` items of the list: the wanted ones, then one of each group and stock category in turn."""
    chosen = [r for r in rows if r["name_bn"] in WANTED]
    kinds: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        if row not in chosen:
            kinds.setdefault((row["group_code"], (row["pool_codes"] or [""])[0]), []).append(row)
    while len(chosen) < size and any(kinds.values()):
        for key in sorted(kinds):
            if kinds[key] and len(chosen) < size:
                chosen.append(kinds[key].pop(0))
    return chosen


@br_seed(order=16, name="items_clean")
def seed_items_clean(ctx: SeedContext) -> None:
    """The clean pilot item list (`fixtures/items_clean.json`, made by `export_clean_items`). The fixture says whether
    BR has approved the mapping; until then these are the rules' suggestion. Items found by Bangla name stay."""
    import json
    from pathlib import Path

    from django.conf import settings

    from apps.br_org.demo_cast import cast

    if not getattr(settings, "BR_SEED_ITEMS", True):  # the tests seed the organogram only
        return
    actor = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
    if actor is None:
        raise NotFoundError()
    organization = org_services.br_organization()
    data = json.loads((Path(__file__).parent / "fixtures" / "items_clean.json").read_text(encoding="utf-8"))
    if data.get("approved") is False:
        logger.warning("items_clean: the item list is not approved by BR; seeding it for the demo only")
    if cast().items:
        data["items"] = small_list(data["items"], cast().items)
    for item in services_cleanup.import_fixture(actor, organization, data, demo=True):
        ctx.record(item)
        ctx.result.created += 1
    ctx.result.existing += len(data["items"]) - ctx.result.created
    names = [x["name_bn"] for x in data["items"]]
    services_cleanup.allow_recovered(
        actor, organization, Item.objects.filter(organization=organization, name_bn__in=names)
    )
