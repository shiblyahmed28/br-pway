"""br_items: creating one item from the item master screen. The same steps as the clean-up approval (core's item
service, then the BR profile and allowed pools), so a hand-made item and an imported one look alike."""

from __future__ import annotations

from typing import Any

from django.db import transaction

from apps.masterdata.models import Item
from core.accounts.models import User
from core.organizations.models import Organization

from . import selectors
from .services import _invalid
from .services_cleanup import _make_item


@transaction.atomic
def create_item(
    actor: User, organization: Organization, data: dict[str, Any], *, confirm_similar: bool = False
) -> Item:
    """A new item. When its clean name already exists (or is an old spelling of an item), nothing is created unless the
    caller says `confirm_similar`: the screen shows the merge warning first."""
    name = str(data["name_bn"]).strip()
    if not name:
        raise _invalid("name_bn", "Name is required.", "নাম আবশ্যক।", "required")
    similar = selectors.similar_items(organization, name)
    if similar and not confirm_similar:
        raise _invalid(
            "name_bn", f"An item with this name exists: {similar[0]['code']}.",
            f"এই নামে আইটেম আছে: {similar[0]['code']}।", "similar_item",
        )  # fmt: skip
    if not data.get("pool_codes"):
        raise _invalid("pool_codes", "Choose at least one category.", "কমপক্ষে একটি ক্যাটাগরি বেছে নিন।", "no_pool")
    from apps.inventory.models import StockPool
    from apps.masterdata.models import UOM

    from .cleanup import normalize

    pools = [str(c).upper() for c in data["pool_codes"]]
    known = set(StockPool.objects.for_org(organization).filter(is_active=True).values_list("code", flat=True))
    if not set(pools) <= known:
        raise _invalid("pool_codes", "A category code is unknown.", "একটি ক্যাটাগরি কোড অজানা।", "unknown_pool")
    unit = data.get("unit_code") or "NOS"
    if not UOM.objects.for_org(organization).filter(code=unit, is_active=True).exists():
        raise _invalid("unit_code", "The unit is unknown.", "একক অজানা।", "unknown_unit")
    group = data.get("group_code") or "MISC"
    if group not in {g[0] for g in normalize.GROUPS_BY_CODE}:
        raise _invalid("group_code", "The item group is unknown.", "আইটেম গ্রুপ অজানা।", "unknown_group")
    spec = {
        "name_bn": name, "name_en": str(data.get("name_en", "")).strip(),
        "group_code": group,
        "pool_codes": pools, "unit_code": unit,
        "gauge": data.get("gauge") or "NA", "rail_section": data.get("rail_section", ""), "legacy_names": [],
    }  # fmt: skip
    return _make_item(actor, organization, spec)


def reclassify(actor: User, organization: Organization, item: Any, data: dict[str, Any]) -> Any:
    """Change an item's group, and its unit while it has no stock movements (D-BR-074). The lock is core's: its
    `update_item` refuses a new base unit once the item has moved, so the ledger's quantities never change meaning."""
    from apps.inventory.models import StockPool  # noqa: F401
    from apps.masterdata import services as md
    from apps.masterdata.models import UOM

    from .cleanup import normalize
    from .services_cleanup import _category

    patch: dict[str, Any] = {}
    if "group_code" in data:
        group = str(data["group_code"]).upper()
        if group not in {g[0] for g in normalize.GROUPS_BY_CODE}:
            raise _invalid("group_code", "The item group is unknown.", "আইটেম গ্রুপ অজানা।", "unknown_group")
        patch["category"] = _category(actor, organization, group).pk
    if "unit_code" in data:
        uom = UOM.objects.for_org(organization).filter(code=str(data["unit_code"]).upper(), is_active=True).first()
        if uom is None:
            raise _invalid("unit_code", "The unit is unknown.", "একক অজানা।", "unknown_unit")
        patch.update(base_uom=uom.pk, purchase_uom=uom.pk, issue_uom=uom.pk)
    return md.update_item(actor, item, patch) if patch else item
