"""How a store is called. This is the only code that builds the name (docs/WORKFLOW.md, "Office rules").

The place (`Office.place_bn`, `place_en`: "রাজবাড়ী") is what the Admin types. The shown name (`Office.name_bn`, `name_en`:
"SSAE/WAY-রাজবাড়ী") is made here from the setting `br.store.name_format` and written to the office, its org unit and its
warehouse, so every screen, paper, report, message and export shows it without building it again. Other offices are
called by their place name as it is.
"""

from __future__ import annotations

import uuid

from django.db import transaction

from apps.warehouses import services as warehouse_services
from core.organizations import services as org_services
from core.organizations.models import Organization
from core.rbac import services as rbac_services
from core.settings_registry import selectors as settings_selectors

from .models import Office, OfficeLevel

FORMAT = "br.store.name_format"


def shown_name(level: OfficeLevel, place: str, organization: Organization) -> str:
    """The name everybody reads for an office of this level at `place`."""
    if not level.is_store:
        return place
    return str(settings_selectors.get(FORMAT, org=organization)).replace("{name}", place)


def write_names(office: Office) -> bool:
    """Make the shown names of the office again and copy them to its org unit and warehouse. True when they changed."""
    organization = office.organization
    names = {
        "name_bn": shown_name(office.level, office.place_bn, organization),
        "name_en": shown_name(office.level, office.place_en, organization),
    }
    if (office.name_bn, office.name_en) == (names["name_bn"], names["name_en"]):
        return False
    before = (office.name_bn, office.name_en)
    office.name_bn, office.name_en = names["name_bn"], names["name_en"]
    office.save(update_fields=["name_bn", "name_en", "updated_at"])
    org_services.update_org_unit(None, office.org_unit, dict(names))  # type: ignore[arg-type]
    if office.warehouse is not None:
        warehouse_services.update_warehouse(None, office.warehouse, dict(names))
    for profile in office.role_profiles.select_related("role"):  # "Store Keeper, SSAE/WAY-Rajbari"
        role = profile.role
        if role.name_bn.endswith(before[0]) and role.name_en.endswith(before[1]):
            changes = {
                "name_bn": role.name_bn.removesuffix(before[0]) + office.name_bn,
                "name_en": role.name_en.removesuffix(before[1]) + office.name_en,
            }
            rbac_services.update_role(None, role, changes)  # type: ignore[arg-type]  # the system does it
    return True


@transaction.atomic
def on_format_changed(organization_id: uuid.UUID) -> None:
    """The Admin changed the format: every store gets its new name at once."""
    stores = Office.objects.filter(organization_id=organization_id, level__is_store=True)
    for office in stores.select_related("level", "organization", "org_unit", "warehouse"):
        write_names(office)
