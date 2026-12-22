"""br_sync_roles: roles made before a permission joined their template get it; customized roles are left alone."""

from __future__ import annotations

import pytest
from django.core.management import call_command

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
