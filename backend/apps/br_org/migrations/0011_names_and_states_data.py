"""Step 12.3, the data: the name so far becomes the place, stores are shown as the name format says, and the states of
the first build become the new ones. A store that has moved stock is live; the others are prepared by the Admin."""

from django.db import migrations
from django.db.models import Exists, F, OuterRef

FORMAT, DEFAULT = "br.store.name_format", "SSAE/WAY-{name}"


def forward(apps, schema_editor):
    Office = apps.get_model("br_org", "Office")
    Profile = apps.get_model("br_org", "BrRoleProfile")
    Role = apps.get_model("rbac", "Role")
    OrgUnit = apps.get_model("organizations", "OrgUnit")
    Warehouse = apps.get_model("warehouses", "Warehouse")
    Transaction = apps.get_model("inventory", "InventoryTransaction")
    Value = apps.get_model("settings_registry", "SettingValue")
    chosen = {v.organization_id: v.value for v in Value.objects.filter(key=FORMAT) if v.organization_id and v.value}

    Office.objects.update(place_bn=F("name_bn"), place_en=F("name_en"))
    for office in Office.objects.filter(level__is_store=True):
        shape = chosen.get(office.organization_id, DEFAULT)
        old_bn, old_en = office.name_bn, office.name_en
        names = {"name_bn": shape.replace("{name}", old_bn), "name_en": shape.replace("{name}", old_en)}
        Office.objects.filter(pk=office.pk).update(**names)
        OrgUnit.objects.filter(pk=office.org_unit_id).update(**names)
        if office.warehouse_id:
            Warehouse.objects.filter(pk=office.warehouse_id).update(**names)
        for profile in Profile.objects.filter(office=office).select_related("role"):  # "Store Keeper Laksam"
            role = profile.role
            if role.name_bn.endswith(" " + old_bn) and role.name_en.endswith(" " + old_en):
                Role.objects.filter(pk=role.pk).update(
                    name_bn=role.name_bn.removesuffix(" " + old_bn) + ", " + names["name_bn"],
                    name_en=role.name_en.removesuffix(" " + old_en) + ", " + names["name_en"],
                )

    working = Office.objects.filter(status__in=("ACTIVE", "PILOTED"))
    working.filter(level__is_store=False).update(status="LIVE")
    moved = Transaction.objects.filter(warehouse_id=OuterRef("warehouse_id"))
    working.filter(Exists(moved)).update(status="LIVE")
    working.update(status="PREPARING")
    Office.objects.filter(status="INACTIVE").update(status="CLOSED")


def backward(apps, schema_editor):
    Office = apps.get_model("br_org", "Office")
    Profile = apps.get_model("br_org", "BrRoleProfile")
    Role = apps.get_model("rbac", "Role")
    OrgUnit = apps.get_model("organizations", "OrgUnit")
    Warehouse = apps.get_model("warehouses", "Warehouse")
    for office in Office.objects.filter(level__is_store=True):
        names = {"name_bn": office.place_bn, "name_en": office.place_en}
        for profile in Profile.objects.filter(office=office).select_related("role"):
            role = profile.role
            Role.objects.filter(pk=role.pk).update(
                name_bn=role.name_bn.replace(", " + office.name_bn, " " + office.place_bn),
                name_en=role.name_en.replace(", " + office.name_en, " " + office.place_en),
            )
        Office.objects.filter(pk=office.pk).update(**names)
        OrgUnit.objects.filter(pk=office.org_unit_id).update(**names)
        if office.warehouse_id:
            Warehouse.objects.filter(pk=office.warehouse_id).update(**names)
    Office.objects.filter(status__in=("LIVE", "PREPARING")).update(status="ACTIVE")
    Office.objects.filter(status="CLOSED").update(status="INACTIVE")


class Migration(migrations.Migration):
    dependencies = [
        ("br_org", "0010_names_states_acting"),
        ("inventory", "0023_stock_state_constraints"),
        ("settings_registry", "0003_settingchange"),
        ("warehouses", "0003_location_path_400_and_pattern_index"),
    ]

    operations = [migrations.RunPython(forward, backward)]
