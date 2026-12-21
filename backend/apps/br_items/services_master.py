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
        raise _invalid("pool_codes", "Choose at least one pool.", "কমপক্ষে একটি পুল বেছে নিন।", "no_pool")
    spec = {
        "name_bn": name, "name_en": str(data.get("name_en", "")).strip(),
        "group_code": data.get("group_code") or "MISC",
        "pool_codes": list(data["pool_codes"]), "unit_code": data.get("unit_code") or "NOS",
        "gauge": data.get("gauge") or "NA", "rail_section": data.get("rail_section", ""), "legacy_names": [],
    }  # fmt: skip
    return _make_item(actor, organization, spec)
