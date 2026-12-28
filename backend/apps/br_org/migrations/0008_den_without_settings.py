"""Only the Admin changes settings (docs/WORKFLOW.md). The DEN roles of the first build held the right; the server
refuses it since 11.3, and this takes it out of the roles and their template, so the menu does not show the page."""

from django.db import migrations

RIGHT = "br.settings.manage"


def take_away(apps, schema_editor):
    Template = apps.get_model("br_org", "OfficeRoleTemplate")
    Profile = apps.get_model("br_org", "BrRoleProfile")
    RolePermission = apps.get_model("rbac", "RolePermission")
    for template in Template.objects.filter(post="DEN"):
        if RIGHT in template.permissions:
            template.permissions = [c for c in template.permissions if c != RIGHT]
            template.save(update_fields=["permissions"])
    dens = Profile.objects.filter(post="DEN")
    RolePermission.objects.filter(role_id__in=dens.values("role_id"), permission__code=RIGHT).delete()
    from core.rbac.selectors import bump_rbac_version

    for organization_id in set(dens.values_list("role__organization_id", flat=True)):
        bump_rbac_version(organization_id)  # signed-in people get their new rights at once


class Migration(migrations.Migration):
    dependencies = [("br_org", "0007_language_of_staff"), ("rbac", "0004_assignment_excluded_warehouses")]

    operations = [migrations.RunPython(take_away, migrations.RunPython.noop)]
