"""br_sync_roles: roles made before a permission joined their template get it; customized roles are left alone."""

from __future__ import annotations

import pytest
from django.core.management import call_command

from apps.br_org.models import BrRoleProfile
from apps.br_org.role_sync import sync_roles
from apps.br_org.tests.test_scope import holder
from core.rbac.models import Role, RolePermission

pytestmark = pytest.mark.django_db


def codes(role):
    return set(RolePermission.objects.filter(role=role).values_list("permission__code", flat=True))


def test_a_role_missing_a_template_permission_gets_it(org, admin, seeded_output):
    holder(org, "AEN-CML")
    role = Role.objects.get(code="AEN-CML")
    RolePermission.objects.filter(role=role, permission__code="br.transfer.order").delete()
    assert "br.transfer.order" not in codes(role)
    report = sync_roles()
    assert "br.transfer.order" in codes(role) and report.roles_changed >= 1 and report.added >= 1
    assert sync_roles().added == 0  # a second run changes nothing


def test_customized_roles_are_left_alone_and_prune_removes_extras(org, admin, seeded_output):
    holder(org, "AEN-CML")
    role = Role.objects.get(code="AEN-CML")
    RolePermission.objects.filter(role=role, permission__code="br.pr.view").delete()
    Role.objects.filter(pk=role.pk).update(is_customized=True)
    report = sync_roles()
    assert "br.pr.view" not in codes(role) and "AEN-CML" in report.customized
    Role.objects.filter(pk=role.pk).update(is_customized=False)
    from core.rbac.models import Permission

    RolePermission.objects.create(role=role, permission=Permission.objects.get(code="br.store.receive"))
    assert sync_roles().removed == 0  # additive by default
    assert sync_roles(prune=True).removed >= 1 and "br.store.receive" not in codes(role)


def test_the_command_has_a_dry_run(org, admin, seeded_output, capsys):
    holder(org, "AEN-CML")
    role = Role.objects.get(code="AEN-CML")
    RolePermission.objects.filter(role=role, permission__code="br.pr.view").delete()
    call_command("br_sync_roles", "--dry-run")
    assert "dry run" in capsys.readouterr().out and "br.pr.view" not in codes(role)


def test_the_map_flags_of_a_role_count_as_its_permissions(org, admin, seeded_output):
    """Chrome walk 6: `--prune` took the rail map away from every role, and no later run gave it back."""
    holder(org, "AEN-CML")
    role = Role.objects.get(code="AEN-CML")
    assert "br.map.view" in codes(role)
    sync_roles(prune=True)
    assert "br.map.view" in codes(role)
    RolePermission.objects.filter(role=role, permission__code="br.map.view").delete()
    sync_roles()
    assert "br.map.view" in codes(role) and "br.map.edit" not in codes(role)
    BrRoleProfile.objects.filter(role=role).update(map_view=False)
    sync_roles(prune=True)
    assert "br.map.view" not in codes(role)


def test_a_permission_that_came_with_an_update_reaches_the_officers_and_the_admin(org, admin, seeded_output):
    """12.3: on an install that already ran, the code was not in the permission table yet, and nobody got the right."""
    from core.rbac.models import Permission

    holder(org, "AEN-CML")
    aen, boss = Role.objects.get(code="AEN-CML"), Role.objects.get(code="BR-ADMIN")
    new = Permission.objects.filter(code="br.acting.manage")
    RolePermission.objects.filter(permission__in=new).delete()
    new.delete()
    call_command("br_sync_roles", "--dry-run")
    assert not new.exists()  # a dry run saves nothing
    report = sync_roles()
    assert report.unknown == []
    assert "br.acting.manage" in codes(aen) & codes(boss)
    assert sync_roles().added == 0
