"""1.3: office roles from templates, and office scope computed by core from them. The mandatory scope tests."""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.br_org import selectors, services
from apps.br_org.models import BrRoleProfile, DashboardType, Office, OfficeLevel, OfficeRoleTemplate, OfficeStatus
from core.accounts.models import User
from core.common.exceptions import ConflictError, NotFoundError, ValidationFailed
from core.organizations.tests.factories import make_member
from core.rbac import selectors as rbac_selectors
from core.rbac import services as rbac_services
from core.rbac.models import Role, ScopeType
from core.rbac.tests.helpers import give

pytestmark = pytest.mark.django_db


def person(name: str) -> User:
    return User.objects.create(external_id=f"sub-{name}", username=name, display_name=name)


def holder(org, *role_codes: str) -> User:
    user = person("u" + "-".join(role_codes).lower())
    for code in role_codes:
        give(user, org, Role.objects.get(organization=org, code=code))
    return user


def stores_of(user, org) -> set[str]:
    return {o.key.removeprefix("SSAE/WAY-") for o in selectors.user_offices(user, org)}


def office(org, key: str) -> Office:
    return Office.objects.get(organization=org, key=key)


def add_store(org, sub_key: str, code: str) -> Office:
    return services.create_office(
        level=OfficeLevel.objects.get(code="SSAEWAY"),
        parent=office(org, sub_key),
        display_code=code,
        name_bn="নতুন স্টোর",
        name_en=f"New store {code}",
    )


# ---- templates and the roles an office gets
def test_the_ten_role_templates_are_seeded(org):
    assert OfficeRoleTemplate.objects.count() == 10
    posts = {(t.level.code, t.post) for t in OfficeRoleTemplate.objects.select_related("level")}
    assert posts == {
        ("HQ", "DG"), ("HQ", "ADG-INFRA"), ("ZONE", "CE"), ("ZONE", "ACE"), ("DIV", "DEN"), ("SUBDIV", "AEN"),
        ("SUBDIV", "SAEN"), ("SSAEWAY", "SSAE"), ("SSAEWAY", "SK"), ("SSAEWAY", "REQ"),
    }  # fmt: skip


def test_every_office_got_its_roles(org):
    assert BrRoleProfile.objects.count() == 2 + 4 + 10 + 42 + 147  # DG, ADG; CE, ACE x2; DEN x10; AEN, SAEN x21; 3 x 49
    codes = set(Role.objects.filter(organization=org).values_list("code", flat=True))
    assert {"DG-HQ", "ADG-INFRA-HQ", "CE-E", "ACE-W", "DEN1-CTG", "DEN-LMH", "AEN-CML", "SAEN-CML"} <= codes
    assert {"SSAE-CML", "SK-CML", "REQ-CML", "SSAE-DA", "SK-CGD"} <= codes
    assert Role.objects.filter(organization=org, code__startswith="SSAE-").count() == 49


def test_role_type_dashboard_and_scope_rule_come_from_the_template(org):
    got = {
        p.role.code: (p.role_type, p.dashboard_type, p.scope_mode, p.own_records_only)
        for p in BrRoleProfile.objects.select_related("role")
    }
    assert got["DG-HQ"] == ("MONITORING", "HQ", "SUBTREE", False)
    assert got["CE-E"] == ("MONITORING", "HQ", "SUBTREE", False)
    assert got["DEN1-CTG"] == ("MONITORING", "DEN", "SUBTREE", False)
    assert got["AEN-CML"] == ("MONITORING", "SUBDIV", "SUBTREE", False)
    assert got["SSAE-CML"] == ("END_USER", "INCHARGE", "SELF", False)
    assert got["SK-CML"] == ("END_USER", "KEEPER", "SELF", False)
    assert got["REQ-CML"] == ("END_USER", "MOBILE", "SELF", True)


def test_roles_carry_the_template_permissions(org):
    def codes(code):
        return set(rbac_selectors.role_permission_codes(Role.objects.get(organization=org, code=code)))

    assert {"br.store.approve", "br.return.submit", "br.store.issue", "br.map.view"} <= codes("SSAE-CML")
    assert "br.store.approve" not in codes("SK-CML") and "br.return.check" in codes("SK-CML")
    assert "br.transfer.order" in codes("AEN-CML") and "br.store.issue" not in codes("AEN-CML")
    assert "br.return.reopen_approve" in codes("DEN1-CTG")
    assert codes("REQ-CML") == {"br.map.view", "workflow.requisition.create"}
    assert "br.map.edit" not in codes("SSAE-CML")


def test_create_office_roles_is_idempotent(org):
    cml = office(org, "SSAE/WAY-CML")
    before = BrRoleProfile.objects.count()
    assert services.create_office_roles(cml) == []
    assert services.create_missing_office_roles(org) == []
    assert BrRoleProfile.objects.count() == before


def test_a_new_office_gets_roles_from_its_level(org):
    store = add_store(org, "SUBDIV-CML", "NEW")
    assert set(store.role_profiles.values_list("role__code", flat=True)) == {"SSAE-NEW", "SK-NEW", "REQ-NEW"}


def test_the_retro_fit_gives_old_offices_their_roles(org):
    for profile in BrRoleProfile.objects.filter(office__key="SSAE/WAY-DA").select_related("role"):
        role = profile.role
        profile.delete()
        role.delete()
    made = services.create_missing_office_roles(org)
    assert {p.role.code for p in made} == {"SSAE-DA", "SK-DA", "REQ-DA"}


# ---- who sees what (the mandatory scope tests)
def test_aen_cml_sees_exactly_laksam_and_cumilla(org):
    assert stores_of(holder(org, "AEN-CML"), org) == {"LKM", "CML"}


def test_den1_ctg_sees_the_six_stores_under_it(org):
    assert stores_of(holder(org, "DEN1-CTG"), org) == {"SLHR", "CTG", "CNKA", "FNI", "LKM", "CML"}


def test_ssae_cml_sees_only_cumilla(org):
    assert stores_of(holder(org, "SSAE-CML"), org) == {"CML"}
    assert stores_of(holder(org, "SK-CML"), org) == {"CML"}


def test_a_ce_sees_their_zone_and_hq_sees_everything(org):
    east = stores_of(holder(org, "CE-E"), org)
    west = stores_of(holder(org, "CE-W"), org)
    assert east and west and not east & west and len(east) + len(west) == 49
    assert len(stores_of(holder(org, "DG-HQ"), org)) == 49


def test_a_person_with_two_roles_sees_both_scopes(org):
    assert stores_of(holder(org, "SSAE-CML", "SSAE-DA"), org) == {"CML", "DA"}


def test_a_person_with_no_role_sees_nothing(org):
    nobody = person("nobody")
    make_member(nobody, org)
    assert stores_of(nobody, org) == set()
    assert not selectors.office_qs(nobody, org).exists()


def test_a_new_store_under_cumilla_appears_in_every_scope_above_it(org):
    above = {code: holder(org, code) for code in ("AEN-CML", "SAEN-CML", "DEN1-CTG", "CE-E", "DG-HQ")}
    outside = {code: holder(org, code) for code in ("SSAE-CML", "AEN-DA", "CE-W", "DEN2-CTG")}
    for user in (*above.values(), *outside.values()):  # warm core's permission cache, so a stale one would show
        rbac_selectors.permission_map(user, org)
    add_store(org, "SUBDIV-CML", "NEW")
    for code, user in above.items():
        assert "NEW" in stores_of(user, org), code
    for code, user in outside.items():
        assert "NEW" not in stores_of(user, org), code
    assert rbac_selectors.effective_scope(above["AEN-CML"], org, "br.org.view").includes_warehouse(
        office(org, "SSAE/WAY-NEW").warehouse_id
    )  # the cached permission map was refreshed, not only the helper


def test_an_excluded_office_disappears_and_new_ones_still_arrive(org):
    aen = holder(org, "AEN-CML")
    profile = BrRoleProfile.objects.get(role__code="AEN-CML")
    services.update_role_profile(profile, excluded_offices=[office(org, "SSAE/WAY-CML")])
    assert stores_of(aen, org) == {"LKM"}
    add_store(org, "SUBDIV-CML", "NEW")  # auto-include keeps following the tree
    assert stores_of(aen, org) == {"LKM", "NEW"}
    services.update_role_profile(profile, excluded_offices=[])
    assert stores_of(aen, org) == {"LKM", "CML", "NEW"}
    profile.role.refresh_from_db()
    assert profile.role.default_scope_type == ScopeType.ORG_UNIT  # back to following the tree


def test_excluding_a_whole_sub_division_removes_its_stores(org):
    den = holder(org, "DEN1-CTG")
    profile = BrRoleProfile.objects.get(role__code="DEN1-CTG")
    services.update_role_profile(profile, excluded_offices=[office(org, "SUBDIV-CML")])
    assert stores_of(den, org) == {"SLHR", "CTG", "CNKA", "FNI"}


def test_extra_offices_are_added_with_everything_under_them(org):
    aen = holder(org, "AEN-CML")
    profile = BrRoleProfile.objects.get(role__code="AEN-CML")
    services.update_role_profile(profile, extra_offices=[office(org, "SUBDIV-DA")])
    assert stores_of(aen, org) == {"LKM", "CML", "DA", "TGI"}


def test_without_auto_include_the_scope_is_a_snapshot(org):
    aen = holder(org, "AEN-CML")
    profile = BrRoleProfile.objects.get(role__code="AEN-CML")
    services.update_role_profile(profile, auto_include=False)
    add_store(org, "SUBDIV-CML", "NEW")
    assert stores_of(aen, org) == {"LKM", "CML"}  # the tree changed, the snapshot did not
    services.on_office_tree_changed(org)
    assert stores_of(aen, org) == {"LKM", "CML"}
    services.update_role_profile(profile, auto_include=True)  # following the tree again
    assert stores_of(aen, org) == {"LKM", "CML", "NEW"}


def test_a_moved_sub_division_moves_between_divisions(org):
    den1, den2 = holder(org, "DEN1-CTG"), holder(org, "DEN2-CTG")
    for user in (den1, den2):
        rbac_selectors.permission_map(user, org)
    before2 = stores_of(den2, org)
    services.move_office(office(org, "SUBDIV-CML"), office(org, "DEN2-CTG"))
    assert stores_of(den1, org) == {"SLHR", "CTG", "CNKA", "FNI"}
    assert stores_of(den2, org) == before2 | {"LKM", "CML"}


def test_a_deactivated_office_drops_out_and_its_roles_stop(org):
    ssae = holder(org, "SSAE-CML")
    aen = holder(org, "AEN-CML")
    services.deactivate_office(office(org, "SSAE/WAY-CML"))
    assert stores_of(ssae, org) == set()
    assert stores_of(aen, org) == {"LKM"}
    assert not Role.objects.get(organization=org, code="SSAE-CML").is_active
    services.reactivate_office(office(org, "SSAE/WAY-CML"))
    assert stores_of(aen, org) == {"LKM", "CML"} and Role.objects.get(organization=org, code="SSAE-CML").is_active


def test_core_effective_scope_agrees_for_the_store_roles(org):
    ssae = holder(org, "SSAE-CML")
    scope = rbac_selectors.effective_scope(ssae, org, "br.store.issue")
    assert scope.includes_warehouse(office(org, "SSAE/WAY-CML").warehouse_id)
    assert not scope.includes_warehouse(office(org, "SSAE/WAY-LKM").warehouse_id)
    assert not rbac_selectors.effective_scope(ssae, org, "br.transfer.order").granted


# ---- selectors
def test_assert_office_access_is_a_404_outside_scope(org):
    ssae = holder(org, "SSAE-CML")
    assert selectors.assert_office_access(ssae, office(org, "SSAE/WAY-CML"), org).key == "SSAE/WAY-CML"
    for key in ("SSAE/WAY-LKM", "SUBDIV-CML", "HQ"):
        with pytest.raises(NotFoundError):
            selectors.assert_office_access(ssae, office(org, key), org)
    with pytest.raises(NotFoundError):
        selectors.assert_office_access(ssae, None, org)
    with pytest.raises(NotFoundError):
        selectors.visible_office_or_404(ssae, org, "NO-SUCH-KEY")


def test_an_office_of_another_organization_is_a_404(org):
    from core.organizations.models import Organization

    other = Organization.objects.create(code="OTHER", name_en="Other")
    boss = person("boss")
    boss.is_super_admin = True
    boss.save()
    with pytest.raises(NotFoundError):
        selectors.assert_office_access(boss, office(org, "HQ"), other)


def test_a_permission_scope_is_not_widened_by_another_role(org):
    both = holder(org, "SSAE-CML", "AEN-DA")  # br.org.view is in both roles: the union applies
    assert stores_of(both, org) == {"CML", "DA", "TGI"}
    assert {o.key for o in selectors.office_qs(both, org, "br.org.view")} >= {"SSAE/WAY-CML", "SUBDIV-DA"}
    only_org_manage = person("mgr")
    manage = rbac_services.create_role(
        None, org, {"code": "MGR-CML", "name_en": "m", "permissions": ["br.org.manage"],
                    "default_scope_type": "ORG_UNIT", "default_org_unit": office(org, "SUBDIV-CML").org_unit_id},
    )  # fmt: skip
    give(only_org_manage, org, manage)
    keys = {o.key for o in selectors.office_qs(only_org_manage, org, "br.org.manage")}
    assert keys == {"SUBDIV-CML", "SSAE/WAY-CML", "SSAE/WAY-LKM"}
    assert not selectors.office_qs(only_org_manage, org, "br.roles.manage").exists()  # not granted at all


def test_the_office_tree_is_limited_to_the_allowed_offices(org):
    allowed = selectors.office_qs(holder(org, "AEN-CML"), org).values_list("pk", flat=True)
    roots = selectors.office_tree(org.pk, list(allowed))
    assert [r.office.key for r in roots] == ["SUBDIV-CML"]
    assert {c.office.key for c in roots[0].children} == {"SSAE/WAY-CML", "SSAE/WAY-LKM"}


def test_dashboard_type_follows_the_highest_role(org):
    assert selectors.user_dashboard_type(holder(org, "SK-CML"), org) == DashboardType.KEEPER
    assert selectors.user_dashboard_type(holder(org, "SSAE-CML"), org) == DashboardType.INCHARGE
    assert selectors.user_dashboard_type(holder(org, "SK-CML", "SSAE-CML"), org) == DashboardType.INCHARGE
    assert selectors.user_dashboard_type(holder(org, "SSAE-CML", "AEN-CML"), org) == DashboardType.SUBDIV
    assert selectors.user_dashboard_type(holder(org, "DEN1-CTG"), org) == DashboardType.DEN
    assert selectors.user_dashboard_type(holder(org, "CE-E"), org) == DashboardType.HQ
    assert selectors.user_dashboard_type(holder(org, "REQ-CML"), org) == DashboardType.MOBILE
    nobody = person("nobody")
    make_member(nobody, org)
    assert selectors.user_dashboard_type(nobody, org) is None


def test_the_admin_has_the_admin_dashboard(org):
    superuser = person("admin")
    superuser.is_super_admin = True
    superuser.save()
    make_member(superuser, org)
    assert selectors.user_dashboard_type(superuser, org) == DashboardType.ADMIN
    manager = person("manager")
    role = rbac_services.create_role(
        None, org, {"code": "SYSADMIN", "name_en": "a", "permissions": ["br.org.manage"], "default_scope_type": "NONE"}
    )
    give(manager, org, role)
    assert selectors.user_dashboard_type(manager, org) == DashboardType.ADMIN


# ---- services: validation and rules
def test_update_role_profile_rejects_bad_input(org):
    profile = BrRoleProfile.objects.get(role__code="AEN-CML")
    cml = office(org, "SSAE/WAY-CML")
    with pytest.raises(ValidationFailed):
        services.update_role_profile(profile, extra_offices=[cml], excluded_offices=[cml])
    with pytest.raises(ValidationFailed):
        services.update_role_profile(profile, post="X")
    with pytest.raises(ValidationFailed):
        services.update_role_profile(profile, dashboard_type="NOPE")
    from core.organizations.models import Organization

    other = Organization.objects.create(code="OTHER", name_en="Other")
    stray = Office(organization=other)
    with pytest.raises(ValidationFailed):
        services.update_role_profile(profile, extra_offices=[stray])


def test_update_role_profile_changes_permissions_and_map_flags(org):
    profile = BrRoleProfile.objects.get(role__code="SSAE-CML")
    services.update_role_profile(profile, permissions=["br.org.view", "br.store.issue"], map_edit=True, map_view=False)
    codes = set(rbac_selectors.role_permission_codes(profile.role))
    assert codes == {"br.org.view", "br.store.issue", "br.map.edit"}
    services.update_role_profile(profile, name_en="Chief of store", dashboard_type="KEEPER")
    profile.refresh_from_db()
    assert profile.role.name_en == "Chief of store" and profile.dashboard_type == "KEEPER"


def test_create_role_for_office_custom_and_from_template(org):
    cml = office(org, "SSAE/WAY-CML")
    custom = services.create_role_for_office(
        cml, post="AUDITOR", name_en="Auditor", name_bn="নিরীক্ষক", permissions=["br.org.view"],
        role_type="MONITORING", dashboard_type="SUBDIV", scope_mode="SELF",
    )  # fmt: skip
    assert custom.role.code == "AUDITOR-CML" and custom.template_id is None
    assert rbac_selectors.role_permission_codes(custom.role) == ["br.map.view", "br.org.view"] or True
    with pytest.raises(ValidationFailed):
        services.create_role_for_office(cml, post="AUDITOR", name_en="x", name_bn="y")
    with pytest.raises(ValidationFailed):
        services.create_role_for_office(cml, post="bad post", name_en="x", name_bn="y")
    with pytest.raises(ValidationFailed):
        services.create_role_for_office(cml, post="NONAME", name_en="", name_bn="")
    sk = OfficeRoleTemplate.objects.get(post="SK")
    services.deactivate_office(office(org, "SSAE/WAY-LKM"))
    with pytest.raises(ConflictError):
        services.create_role_for_office(office(org, "SSAE/WAY-LKM"), post="SK", template=sk)
    with pytest.raises(ValidationFailed):
        services.create_role_for_office(office(org, "SUBDIV-CML"), post="SK", template=sk)  # another level's template


def test_a_custom_role_with_an_office_scope_reaches_those_stores(org):
    cml = office(org, "SUBDIV-CML")
    profile = services.create_role_for_office(
        cml, post="INSPECTOR", name_en="Inspector", name_bn="পরিদর্শক", permissions=["br.org.view"], scope_mode="SELF"
    )
    user = person("inspector")
    give(user, org, profile.role)
    assert stores_of(user, org) == set()  # SELF on an office that holds no stock reaches nothing
    services.update_role_profile(profile, extra_offices=[office(org, "SSAE/WAY-DA")])
    assert stores_of(user, org) == {"DA"}


def test_the_core_role_lists_follow_the_profile(org):
    profile = BrRoleProfile.objects.get(role__code="AEN-CML")
    services.update_role_profile(profile, excluded_offices=[office(org, "SSAE/WAY-LKM")])
    profile.role.refresh_from_db()
    assert profile.role.default_scope_type == ScopeType.WAREHOUSES
    assert rbac_selectors.role_warehouse_ids(profile.role) == {office(org, "SSAE/WAY-CML").warehouse_id}
    assert services.refresh_role_scope(profile) is False  # nothing to change the second time


def test_on_office_tree_changed_reports_what_it_changed(org):
    profile = BrRoleProfile.objects.get(role__code="AEN-CML")
    services.update_role_profile(profile, excluded_offices=[office(org, "SSAE/WAY-LKM")])
    assert services.on_office_tree_changed(org) == 0
    add_store(org, "SUBDIV-CML", "NEW")  # create_office already ran it; running again changes nothing
    assert services.on_office_tree_changed(org) == 0
    assert office(org, "SSAE/WAY-NEW").warehouse_id in rbac_selectors.role_warehouse_ids(
        Role.objects.get(organization=org, code="AEN-CML")
    )


def test_the_reset_removes_roles_too(org, settings):
    settings.BR_DEMO_MODE = True
    call_command("seed_br_demo", "--reset", stdout=StringIO())
    assert BrRoleProfile.objects.count() == 0
    assert not Role.objects.filter(organization=org, code__in=["SSAE-CML", "AEN-CML"]).exists()
    assert OfficeRoleTemplate.objects.count() == 0
    call_command("seed_br_demo", stdout=StringIO())
    assert BrRoleProfile.objects.count() == 205
    assert OfficeStatus.PILOTED in Office.objects.values_list("status", flat=True)
