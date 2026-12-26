"""A permission added after the templates were first seeded reaches the existing templates and roles (re-seed)."""

import pytest

from apps.br_org import seeding
from apps.br_org.models import OfficeRoleTemplate
from core.rbac import selectors as rbac_selectors
from core.rbac.models import Role, RolePermission

pytestmark = pytest.mark.django_db


def test_an_old_database_gets_the_item_list_permission_on_reseed(org):
    role = Role.objects.get(code="SK-CML")
    RolePermission.objects.filter(role=role, permission__code="br.items.view").delete()
    for t in OfficeRoleTemplate.objects.filter(post__in=("SK", "SSAE")):
        t.permissions = [c for c in t.permissions if c != "br.items.view"]
        t.save(update_fields=["permissions"])
    assert "br.items.view" not in rbac_selectors.role_permission_codes(role)

    seeding.run(only="later_template_codes")

    assert "br.items.view" in rbac_selectors.role_permission_codes(role)
    assert "br.items.manage" not in rbac_selectors.role_permission_codes(role)
    assert all("br.items.view" in t.permissions for t in OfficeRoleTemplate.objects.filter(post__in=("SK", "SSAE")))
    seeding.run(only="later_template_codes")  # safe to run again
