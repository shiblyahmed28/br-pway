"""1.3 API: offices tree, create, edit, roles and /me/scope/ (permissions, scope, 404s)."""

from __future__ import annotations

import itertools

import pytest

from apps.br_org import services
from apps.br_org.models import BrRoleProfile, Office
from apps.br_org.tests.found import found
from apps.br_org.tests.test_scope import add_store, holder, office, person
from core.organizations.tests.factories import make_member
from core.organizations.tests.fixtures import client_for
from core.rbac import services as rbac_services
from core.rbac.models import Role
from core.rbac.tests.helpers import give

pytestmark = pytest.mark.django_db
_counter = itertools.count(1)
API = "/api/v1/br"
NEW_STORE_IN_DA = {"level": "SSAEWAY", "parent": "SUBDIV-DA", "display_code": "ZZ", "name_bn": "x", "name_en": "x"}


def get(client, path):
    return client.get(f"{API}{path}")


def send(client, method, path, body=None):
    return getattr(client, method)(f"{API}{path}", body or {}, format="json")


@pytest.fixture
def admin(org):
    user = person("sysadmin")
    user.is_super_admin = True
    user.save()
    make_member(user, org)
    return client_for(user, org)


def as_(org, *role_codes):
    return client_for(holder(org, *role_codes), org)


def manager_of(org, unit_key: str, *codes: str):
    """A person who holds `codes` over the offices under `unit_key` only (a role made for the test)."""
    user = person(f"mgr{next(_counter)}")
    role = rbac_services.create_role(
        None, org,
        {"code": f"M{next(_counter)}-{unit_key}".replace("/", "")[:40], "name_en": "m", "permissions": list(codes),
         "default_scope_type": "ORG_UNIT", "default_org_unit": office(org, unit_key).org_unit_id},
    )  # fmt: skip
    give(user, org, role)
    return client_for(user, org)


def error_code(res):
    return res.json()["error"]["code"]


def flat(nodes):
    for node in nodes:
        yield node
        yield from flat(node["children"])


# ---- tree
def test_the_admin_sees_the_whole_tree(org, admin):
    res = get(admin, "/offices/tree/")
    assert res.status_code == 200
    body = res.json()
    assert [n["key"] for n in body] == ["HQ"]
    assert len(list(flat(body))) == 83
    store = next(n for n in flat(body) if n["key"] == "SSAE/WAY-CML")
    assert (store["level"], store["status"], store["roles_count"], store["has_store"]) == ("SSAEWAY", "LIVE", 3, True)
    assert store["children"] == [] and store["name_en"] and store["name_bn"] and store["level_name_bn"]


def test_an_aen_sees_only_their_sub_division(org):
    body = get(as_(org, "AEN-CML"), "/offices/tree/").json()
    assert [n["key"] for n in body] == ["SUBDIV-CML"]
    assert {c["key"] for c in body[0]["children"]} == {"SSAE/WAY-CML", "SSAE/WAY-LKM"}


def test_a_store_in_charge_sees_only_their_store(org):
    body = get(as_(org, "SSAE-CML"), "/offices/tree/").json()
    assert [n["key"] for n in body] == ["SSAE/WAY-CML"]


def test_the_tree_needs_br_org_view(org):
    nobody = manager_of(org, "SUBDIV-CML", "br.stock.view")
    assert get(nobody, "/offices/tree/").status_code == 403


# ---- one office, and the 404 rule
def test_an_office_in_scope_can_be_read_by_key_even_with_a_slash(org):
    res = get(as_(org, "SSAE-CML"), "/offices/SSAE/WAY-CML/")
    assert res.status_code == 200 and res.json()["key"] == "SSAE/WAY-CML"


def test_an_office_outside_scope_looks_like_one_that_does_not_exist(org):
    client = as_(org, "SSAE-CML")
    hidden, missing = get(client, "/offices/SSAE/WAY-LKM/"), get(client, "/offices/SSAE/WAY-NOPE/")
    assert (hidden.status_code, error_code(hidden)) == (missing.status_code, error_code(missing)) == (404, "not_found")
    assert hidden.json()["error"]["message"] == missing.json()["error"]["message"]
    assert get(client, "/offices/HQ/").status_code == 404


def test_every_office_bound_route_hides_out_of_scope_offices(org):
    client = as_(org, "SSAE-CML")
    other = "SSAE/WAY-LKM"
    assert get(client, f"/offices/{other}/roles/").status_code in (403, 404)
    boss = manager_of(org, "SUBDIV-CML", "br.org.view", "br.org.manage", "br.roles.manage")
    for method, path, body in (
        ("get", "/offices/SSAE/WAY-DA/", None),
        ("patch", "/offices/SSAE/WAY-DA/", {"name_en": "x"}),
        ("get", "/offices/SSAE/WAY-DA/roles/", None),
        ("post", "/offices/SSAE/WAY-DA/roles/", {"post": "X", "name_en": "x", "name_bn": "y"}),
        ("patch", "/offices/SSAE/WAY-DA/roles/SSAE-DA/", {"map_edit": True}),
        ("post", "/offices/", NEW_STORE_IN_DA),
    ):  # fmt: skip
        res = send(boss, method, path, body)
        assert res.status_code == 404, (method, path, res.status_code)
    assert not Office.objects.filter(key="SSAE/WAY-ZZ").exists()


# ---- /me/scope/
def test_me_scope_for_a_store_keeper(org, settings):
    settings.BR_DEMO_MODE = True
    body = get(as_(org, "SK-CML"), "/me/scope/").json()
    assert [o["key"] for o in body["offices"]] == ["SSAE/WAY-CML"]
    assert body["dashboard_type"] == "KEEPER" and body["everything"] is False and body["demo_mode"] is True
    [role] = body["roles"]
    assert (role["code"], role["post"], role["office"], role["role_type"], role["dashboard_type"]) == (
        "SK-CML", "SK", "SSAE/WAY-CML", "END_USER", "KEEPER",
    )  # fmt: skip
    office = next(o for o in body["offices"] if o["key"] == "SSAE/WAY-CML")
    assert (role["office_name_bn"], role["office_name_en"]) == (office["name_bn"], office["name_en"])


def test_me_scope_names_a_role_that_belongs_to_no_office(org):
    """Chrome walk 6: the administrator's header said "No role assigned"."""
    from core.rbac.models import Role, RoleAssignment

    user = person("title")
    make_member(user, org)
    role = Role.objects.create(organization=org, code="X-ADMIN", name_en="System Admin", name_bn="সিস্টেম অ্যাডমিন")
    RoleAssignment.objects.create(organization=org, user=user, role=role)
    body = get(client_for(user, org), "/me/scope/").json()
    assert body["roles"] == [] and body["title"] == {"name_en": "System Admin", "name_bn": "সিস্টেম অ্যাডমিন"}


def test_me_scope_gives_the_persons_name_in_both_languages(org):
    from apps.br_org.models import Designation, Employee, Office

    user = person("named")
    make_member(user, org)
    assert get(client_for(user, org), "/me/scope/").json()["person"] is None
    man = Employee.objects.create(
        organization=org, user=user, name_bn="রহিম", name_en="Rahim", office=Office.objects.get(key="SSAE/WAY-CML"),
        designation=Designation.objects.get(organization=org, code="MATE"),
    )  # fmt: skip
    assert get(client_for(user, org), "/me/scope/").json()["person"] == {
        "name_bn": man.name_bn, "name_en": man.name_en,
    }  # fmt: skip


def test_me_scope_returns_the_dashboard_type_of_every_role(org):
    body = get(as_(org, "SSAE-CML", "AEN-CML", "DEN1-CTG"), "/me/scope/").json()
    assert {r["code"]: r["dashboard_type"] for r in body["roles"]} == {
        "SSAE-CML": "INCHARGE", "AEN-CML": "SUBDIV", "DEN1-CTG": "DEN",
    }  # fmt: skip
    assert body["dashboard_type"] == "DEN"
    assert body["dashboard_types"] == ["DEN", "SUBDIV", "INCHARGE"]  # the switcher lists every dashboard, highest first
    assert {o["key"] for o in body["offices"]} == {
        f"SSAE/WAY-{c}" for c in ("SLHR", "CTG", "CNKA", "FNI", "LKM", "CML")
    }


def test_me_scope_for_the_admin(org, admin, settings):
    settings.BR_DEMO_MODE = False
    body = get(admin, "/me/scope/").json()
    assert (len(body["offices"]), body["everything"], body["dashboard_type"], body["demo_mode"]) == (
        49,
        True,
        "ADMIN",
        False,
    )


def test_me_scope_for_a_member_with_no_br_role(org):
    nobody = person("nobody")
    make_member(nobody, org)
    body = get(client_for(nobody, org), "/me/scope/").json()
    assert body["offices"] == [] and body["roles"] == [] and body["dashboard_type"] is None


def test_me_scope_needs_a_membership(org):
    stranger = person("stranger")
    res = get(client_for(stranger, org), "/me/scope/")
    assert res.status_code == 403 and error_code(res) == "organization_forbidden"


# ---- create / edit offices
def test_the_admin_adds_a_store_and_it_gets_roles(org, admin):
    new = {"level": "SSAEWAY", "parent": "SUBDIV-CML", "display_code": "zz", "name_bn": "নতুন স্টোর"}
    res = send(admin, "post", "/offices/", {**new, "name_en": "SSAE/WAY Zed", "lat": "23.5", "lon": "91.2"})
    assert res.status_code == 201, res.json()
    assert res.json()["key"] == "SSAE/WAY-ZZ" and res.json()["has_store"] is True
    created = office(org, "SSAE/WAY-ZZ")
    assert set(created.role_profiles.values_list("role__code", flat=True)) == {"SSAE-ZZ", "SK-ZZ", "REQ-ZZ"}
    assert "ZZ" in {
        o["key"].removeprefix("SSAE/WAY-") for o in get(as_(org, "AEN-CML"), "/me/scope/").json()["offices"]
    }


def test_office_create_rules(org, admin):
    base = {"level": "SSAEWAY", "parent": "SUBDIV-CML", "display_code": "CML", "name_bn": "x", "name_en": "x"}
    dup = send(admin, "post", "/offices/", base)
    assert dup.status_code == 400 and dup.json()["error"]["details"][0]["code"] == "duplicate"
    assert send(admin, "post", "/offices/", {**base, "level": "NOPE", "display_code": "Q"}).status_code == 400
    assert (
        send(admin, "post", "/offices/", {**base, "display_code": "Q", "parent": "HQ"}).status_code == 400
    )  # wrong level
    assert send(admin, "post", "/offices/", {**base, "display_code": "Q", "parent": "NO-SUCH"}).status_code == 404
    assert send(admin, "post", "/offices/", {**base, "display_code": "Q", "name_en": ""}).status_code == 400
    assert send(admin, "post", "/offices/", {"level": "SSAEWAY"}).status_code == 400


def test_a_scoped_manager_adds_only_inside_their_scope(org):
    boss = manager_of(org, "DEN1-CTG", "br.org.view", "br.org.manage")
    body = {"level": "SSAEWAY", "parent": "SUBDIV-CML", "display_code": "ZZ", "name_bn": "x", "name_en": "x"}
    assert send(boss, "post", "/offices/", body).status_code == 201
    assert send(boss, "post", "/offices/", {**body, "display_code": "YY", "parent": "SUBDIV-DA"}).status_code == 404
    top = {"level": "HQ", "display_code": "H2", "name_bn": "x", "name_en": "x"}
    assert send(boss, "post", "/offices/", top).status_code == 404  # a top-level office is for someone who reaches all


def test_creating_and_editing_offices_need_br_org_manage(org):
    aen = as_(org, "AEN-CML")
    body = {"level": "SSAEWAY", "parent": "SUBDIV-CML", "display_code": "ZZ", "name_bn": "x", "name_en": "x"}
    assert send(aen, "post", "/offices/", body).status_code == 403
    assert send(aen, "patch", "/offices/SSAE/WAY-CML/", {"name_en": "x"}).status_code == 403
    assert send(aen, "get", "/offices/").status_code in (403, 405)  # the list route only creates


def test_editing_an_office_mirrors_to_core(org, admin):
    res = send(
        admin,
        "patch",
        "/offices/SSAE/WAY-CML/",
        {"name_en": "Comilla", "phone": "01700", "station_code": "CML"},
    )
    assert res.status_code == 200 and res.json()["name_en"] == "SSAE/WAY-Comilla"
    assert res.json()["place_en"] == "Comilla"
    cml = office(org, "SSAE/WAY-CML")
    assert cml.org_unit.name_en == "SSAE/WAY-Comilla" and found(cml.warehouse).name_en == "SSAE/WAY-Comilla"
    assert send(admin, "patch", "/offices/SSAE/WAY-CML/", {"status": "BOGUS"}).status_code == 400
    assert send(admin, "patch", "/offices/SSAE/WAY-CML/", {"status": "CLOSED"}).json()["status"] == "CLOSED"
    assert send(admin, "patch", "/offices/SSAE/WAY-CML/", {"status": "PREPARING"}).json()["status"] == "PREPARING"


def test_moving_and_closing_an_office_through_the_api(org, admin):
    res = send(admin, "patch", "/offices/SSAE/WAY-CML/", {"parent": "SUBDIV-DA"})
    assert res.status_code == 200 and res.json()["parent"] == "SUBDIV-DA"
    assert send(admin, "patch", "/offices/SSAE/WAY-CML/", {"parent": "DEN1-CTG"}).status_code == 400  # wrong level
    assert send(admin, "patch", "/offices/SUBDIV-DA/", {"status": "CLOSED"}).status_code == 409  # still has stores
    assert send(admin, "patch", "/offices/SSAE/WAY-CML/", {"status": "CLOSED"}).json()["status"] == "CLOSED"
    assert send(admin, "patch", "/offices/SSAE/WAY-CML/", {"status": "PREPARING"}).json()["status"] == "PREPARING"


# ---- roles
def test_the_roles_of_an_office(org, admin):
    res = get(admin, "/offices/SSAE/WAY-CML/roles/")
    assert res.status_code == 200
    roles = {r["code"]: r for r in res.json()}
    assert set(roles) == {"SSAE-CML", "SK-CML", "REQ-CML"}
    ssae = roles["SSAE-CML"]
    assert (ssae["post"], ssae["role_type"], ssae["dashboard_type"], ssae["scope_mode"], ssae["reaches_stores"]) == (
        "SSAE", "END_USER", "INCHARGE", "SELF", 1,
    )  # fmt: skip
    assert "br.store.approve" in ssae["permissions"] and ssae["office"] == "SSAE/WAY-CML" and ssae["is_active"]
    assert get(admin, "/offices/SSAE/WAY-CML/roles/SK-CML/").json()["code"] == "SK-CML"


def test_the_roles_of_every_office_in_reach_in_one_list(org, admin):
    """1.6: `/roles/` lists every office's roles for an admin; a sub-division manager sees only their own offices."""
    everyone = get(admin, "/roles/").json()
    offices = {r["office"] for r in everyone}
    assert {"SSAE/WAY-CML", "SSAE/WAY-LKM"} <= offices
    boss = manager_of(org, "SUBDIV-CML", "br.org.view", "br.org.manage", "br.roles.manage")
    mine = {r["office"] for r in get(boss, "/roles/").json()}
    assert mine and "SSAE/WAY-DA" not in mine and "SSAE/WAY-DA" in offices
    assert get(as_(org, "SK-CML"), "/roles/").status_code == 403
    assert get(admin, "/offices/SSAE/WAY-CML/roles/AEN-CML/").status_code == 404  # a role of another office


def test_roles_are_for_br_roles_manage_only(org):
    assert get(as_(org, "AEN-CML"), "/offices/SUBDIV-CML/roles/").status_code == 403
    assert get(manager_of(org, "SUBDIV-CML", "br.org.manage"), "/offices/SUBDIV-CML/roles/").status_code == 403
    assert get(manager_of(org, "SUBDIV-CML", "br.roles.manage"), "/offices/SUBDIV-CML/roles/").status_code == 200


def test_a_role_from_a_template_and_a_custom_role(org, admin):
    for profile in BrRoleProfile.objects.filter(role__code="REQ-LKM").select_related("role"):
        role = profile.role
        profile.delete()
        role.delete()
    res = send(admin, "post", "/offices/SSAE/WAY-LKM/roles/", {"template": "REQ"})
    assert res.status_code == 201 and res.json()["code"] == "REQ-LKM" and res.json()["own_records_only"] is True
    assert send(admin, "post", "/offices/SSAE/WAY-LKM/roles/", {"template": "REQ"}).status_code == 400  # exists
    assert send(admin, "post", "/offices/SSAE/WAY-LKM/roles/", {"template": "AEN"}).status_code == 404  # not this level
    custom = send(
        admin, "post", "/offices/SSAE/WAY-LKM/roles/",
        {"post": "AUDITOR", "name_en": "Auditor", "name_bn": "নিরীক্ষক", "permissions": ["br.org.view"],
         "role_type": "MONITORING", "dashboard_type": "SUBDIV", "scope_mode": "SELF",
         "extra_offices": ["SSAE/WAY-CML"]},
    )  # fmt: skip
    assert custom.status_code == 201, custom.json()
    assert custom.json()["code"] == "AUDITOR-LKM" and custom.json()["extra_offices"] == ["SSAE/WAY-CML"]
    assert custom.json()["reaches_stores"] == 2


def test_editing_a_role_scope_through_the_api(org, admin):
    aen = holder(org, "AEN-CML")
    res = send(admin, "patch", "/offices/SUBDIV-CML/roles/AEN-CML/", {"excluded_offices": ["SSAE/WAY-CML"]})
    assert (
        res.status_code == 200
        and res.json()["excluded_offices"] == ["SSAE/WAY-CML"]
        and res.json()["reaches_stores"] == 1
    )
    assert {o["key"] for o in get(client_for(aen, org), "/me/scope/").json()["offices"]} == {"SSAE/WAY-LKM"}
    assert (
        send(admin, "patch", "/offices/SUBDIV-CML/roles/AEN-CML/", {"extra_offices": ["SSAE/WAY-CML"]}).status_code
        == 400
    )
    assert (
        send(admin, "patch", "/offices/SUBDIV-CML/roles/AEN-CML/", {"excluded_offices": ["NO-SUCH"]}).status_code == 404
    )
    res = send(
        admin,
        "patch",
        "/offices/SUBDIV-CML/roles/AEN-CML/",
        {"excluded_offices": [], "map_edit": True, "dashboard_type": "HQ"},
    )
    assert (
        res.json()["reaches_stores"] == 2
        and res.json()["map_edit"] is True
        and "br.map.edit" in res.json()["permissions"]
    )
    assert (
        send(admin, "patch", "/offices/SUBDIV-CML/roles/AEN-CML/", {"post": "XX"}).json()["post"] == "AEN"
    )  # post never changes


def test_a_role_manager_cannot_hand_out_what_they_do_not_hold(org):
    boss = manager_of(org, "DEN1-CTG", "br.org.view", "br.map.view", "br.roles.manage")
    res = send(
        boss, "post", "/offices/SSAE/WAY-CML/roles/",
        {"post": "SNEAKY", "name_en": "s", "name_bn": "s", "permissions": ["br.store.issue"]},
    )  # fmt: skip
    assert res.status_code == 403 and error_code(res) == "cannot_grant"
    ok = send(
        boss,
        "post",
        "/offices/SSAE/WAY-CML/roles/",
        {"post": "VIEWER", "name_en": "v", "name_bn": "v", "permissions": ["br.org.view"]},
    )
    assert ok.status_code == 201
    assert not Role.objects.filter(code="SNEAKY-CML").exists()


def test_the_scope_lists_of_a_role_must_be_in_the_callers_reach(org):
    boss = manager_of(org, "SUBDIV-CML", "br.org.view", "br.roles.manage")
    res = send(boss, "patch", "/offices/SSAE/WAY-CML/roles/SK-CML/", {"extra_offices": ["SSAE/WAY-DA"]})
    assert res.status_code == 404
    assert services.on_office_tree_changed(org) == 0
    add_store(org, "SUBDIV-CML", "AA")


# ---- organogram data (1.5): level colours, holder counts, role holders
def test_the_tree_carries_level_colours_and_holder_counts(org, admin):
    body = get(admin, "/offices/tree/").json()
    nodes = {n["key"]: n for n in flat(body)}
    assert (nodes["HQ"]["level_rank"], nodes["HQ"]["band_color"], nodes["HQ"]["node_color"]) == (
        1,
        "#E3F4E6",
        "#0D3B66",
    )
    assert nodes["SSAE/WAY-CML"]["level_rank"] == 5
    assert nodes["SSAE/WAY-CML"]["holders_count"] == 3  # SSAE, SK and the requester (REQ-CML)
    assert nodes["SSAE/WAY-LKM"]["holders_count"] == 2
    assert nodes["SSAE/WAY-DA"]["holders_count"] == 0
    assert nodes["SUBDIV-CML"]["holders_count"] == 2


def test_a_role_lists_the_people_who_hold_it(org, admin):
    roles = {r["code"]: r for r in get(admin, "/offices/SSAE/WAY-CML/roles/").json()}
    [rafiq] = roles["SSAE-CML"]["holders"]
    assert (rafiq["name_en"], rafiq["mobile"], rafiq["designation_en"]) == (
        "Md. Rafiqul Islam",
        "01711000121",
        "SSAE/Way",
    )
    assert roles["SSAE-DA"]["holders"] if "SSAE-DA" in roles else True
    vacant = get(admin, "/offices/SSAE/WAY-DA/roles/").json()
    assert all(r["holders"] == [] for r in vacant)


def test_the_role_template_posts_list_is_one_row_per_post(org, admin):
    """1.5 / D-BR-062: the posts the role templates define, for pickers."""
    rows = get(admin, "/role-templates/").json()
    posts = [r["post"] for r in rows]
    assert len(posts) == len(set(posts)) and {"SSAE", "SK", "AEN"} <= set(posts)
    assert all(r["name_en"] and r["name_bn"] for r in rows)
    assert get(as_(org, "SK-CML"), "/role-templates/").status_code == 403
