"""The Store In-Charge starts a purchase requisition (docs/WORKFLOW.md, "Other store work"; 13.8). The keeper roles of the
first build held the right too; this takes it out of the roles and their template. Drafts stay: the In-Charge sends them.
"""

from django.db import migrations

RIGHT = "br.pr.create"


def take_away(apps, schema_editor):
    Template = apps.get_model("br_org", "OfficeRoleTemplate")
    Profile = apps.get_model("br_org", "BrRoleProfile")
    RolePermission = apps.get_model("rbac", "RolePermission")
    for template in Template.objects.filter(post="SK"):
        if RIGHT in template.permissions:
            template.permissions = [c for c in template.permissions if c != RIGHT]
            template.save(update_fields=["permissions"])
    keepers = Profile.objects.filter(post="SK")
    RolePermission.objects.filter(role_id__in=keepers.values("role_id"), permission__code=RIGHT).delete()
    from core.rbac.selectors import bump_rbac_version

    for organization_id in set(keepers.values_list("role__organization_id", flat=True)):
        bump_rbac_version(organization_id)  # signed-in people get their new rights at once


class Migration(migrations.Migration):
    dependencies = [("br_org", "0011_names_and_states_data"), ("rbac", "0004_assignment_excluded_warehouses")]

    operations = [migrations.RunPython(take_away, migrations.RunPython.noop)]
