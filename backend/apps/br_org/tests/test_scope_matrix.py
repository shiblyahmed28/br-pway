"""1.7: the scope regression matrix. For every kind of seeded role (HQ, zone, DEN, AEN/SAEN, SSAE, SK, REQ) and every
BR endpoint built in phase 1, the answer holds only offices the role reaches, and an office outside it is a 404.

The expected reach is worked out here from the office tree alone (the role's office, plus everything under it unless
the role's scope mode is SELF), never from the code under test."""

from __future__ import annotations

import itertools

import pytest

from apps.br_org.models import BrRoleProfile, Employee, Gang, Office, ScopeMode, Section
from apps.br_org.selectors import descendants
from apps.br_org.tests.test_scope import person
from core.organizations.tests.fixtures import client_for
from core.rbac import services as rbac_services
from core.rbac.models import Role
from core.rbac.tests.helpers import give

pytestmark = pytest.mark.django_db
API = "/api/v1/br"
ALL_BR = ["br.org.view", "br.org.manage", "br.roles.manage", "br.hrm.manage", "br.hrm.manage_own"]
_n = itertools.count(1)

# One role of every seeded kind: post, office level and scope mode differ between them.
ROLE_CODES = [
    "DG-HQ", "ADG-INFRA-HQ", "CE-E", "ACE-W", "DEN1-CTG", "DEN-LMH", "AEN-CML", "SAEN-CML", "AEN-DA",
    "SSAE-CML", "SK-CML", "REQ-CML", "SSAE-LKM", "SK-FNI",
]  # fmt: skip


def reach(code: str) -> set[str]:
    """The keys of every office the role should reach, from the tree alone."""
    profile = BrRoleProfile.objects.select_related("office").get(role__code=code)
    home = profile.office
    keys = {home.key}
    if profile.scope_mode != ScopeMode.SELF:
        keys |= {o.key for o in descendants(home)}
    return keys


def stores(keys: set[str]) -> set[str]:
    return set(
        Office.objects.filter(key__in=keys, level__is_store=True)
        .exclude(status="INACTIVE")
        .values_list("key", flat=True)
    )


def signed_in(org, code: str):
    """A person holding `code`, whose role was given the five BR permissions so every endpoint is open to them."""
    role = Role.objects.get(organization=org, code=code)
    boss = person(f"boss{next(_n)}")
    boss.is_super_admin = True
    boss.save()
    rbac_services.update_role(
        boss, role, {"permissions": sorted({*ALL_BR, *role.permissions.values_list("code", flat=True)})}
    )
    user = person(f"who{next(_n)}")
    give(user, org, role)
    return client_for(user, org)


def office_key(value) -> str:
    return value["key"] if isinstance(value, dict) else value


def rows(res) -> list[dict]:
    assert res.status_code == 200, res.content
    body = res.json()
    return body["results"] if isinstance(body, dict) and "results" in body else body


def tree_keys(nodes) -> set[str]:
    out: set[str] = set()
    for node in nodes:
        out.add(node["key"])
        out |= tree_keys(node.get("children", []))
    return out


@pytest.fixture(params=ROLE_CODES)
def case(request, org):
    code = request.param
    return code, reach(code), signed_in(org, code)


def test_me_scope_lists_exactly_the_stores_in_reach(case):
    code, keys, client = case
    body = client.get(f"{API}/me/scope/").json()
    assert {o["key"] for o in body["offices"]} == stores(keys), code


def test_the_organogram_holds_no_store_outside_reach(case):
    code, keys, client = case
    shown = tree_keys(client.get(f"{API}/offices/tree/").json())
    every_store = set(Office.objects.filter(level__is_store=True).values_list("key", flat=True))
    assert (shown & every_store) == (keys & every_store), code
    # Nothing but the person's reach and the offices above it (the chart's spine) is drawn.
    home = Office.objects.get(role_profiles__role__code=code)
    above, cursor = set(), home.parent
    while cursor is not None:
        above.add(cursor.key)
        cursor = cursor.parent
    assert shown <= keys | above, code


def test_an_office_card_and_its_roles_are_404_outside_reach(case):
    code, keys, client = case
    everyone = list(Office.objects.values_list("key", flat=True))
    outside = [k for k in everyone if k not in keys]
    inside = [k for k in everyone if k in keys]
    for key in outside:
        assert client.get(f"{API}/offices/{key}/roles/").status_code == 404, (code, key)
    for key in inside[:5]:
        assert client.get(f"{API}/offices/{key}/").status_code == 200, (code, key)
        assert client.get(f"{API}/offices/{key}/roles/").status_code == 200, (code, key)
    for key in outside[:60]:  # an office card is not visible by its key alone
        assert client.get(f"{API}/offices/{key}/").status_code == 404, (code, key)


def test_a_role_of_an_office_outside_reach_cannot_be_read_or_changed(case):
    _code, keys, client = case
    foreign = BrRoleProfile.objects.select_related("office").exclude(office__key__in=keys).first()
    if foreign is None:
        pytest.skip("this role reaches every office")
    path = f"{API}/offices/{foreign.office.key}/roles/{foreign.role.code}/"
    assert client.get(path).status_code == 404
    assert client.patch(path, {"name_en": "x"}, format="json").status_code == 404


@pytest.mark.parametrize("name,model", [("employees", Employee), ("sections", Section), ("gangs", Gang)])
def test_hrm_lists_hold_only_rows_of_offices_in_reach(case, name, model):
    code, keys, client = case
    res = client.get(f"{API}/{name}/?page_size=200")
    got = rows(res)
    assert {office_key(r["office"]) for r in got} <= keys, (code, name)
    expected = model.objects.filter(office__key__in=keys).count()
    assert len(got) == min(expected, 200), (code, name)


@pytest.mark.parametrize("name,model", [("employees", Employee), ("sections", Section), ("gangs", Gang)])
def test_hrm_rows_of_other_offices_are_404(case, name, model):
    code, keys, client = case
    foreign = model.objects.exclude(office__key__in=keys).first()
    if foreign is None:
        pytest.skip("this role reaches every office")
    assert client.get(f"{API}/{name}/{foreign.pk}/").status_code == 404, (code, name)
    assert client.patch(f"{API}/{name}/{foreign.pk}/", {}, format="json").status_code == 404, (code, name)


def test_the_hrm_office_filter_cannot_widen_the_list(case):
    code, keys, client = case
    outside = Employee.objects.exclude(office__key__in=keys).values_list("office__key", flat=True).first()
    if outside is None:
        pytest.skip("this role reaches every office")
    assert rows(client.get(f"{API}/employees/?office={outside}")) == [], code


def test_creating_in_an_office_outside_reach_is_refused(case):
    code, keys, client = case
    outside = Office.objects.exclude(key__in=keys).filter(level__is_store=True).first()
    if outside is None:
        pytest.skip("this role reaches every office")
    body = {"name_bn": "ক", "name_en": "Intruder", "designation": "MATE", "office": outside.key}
    res = client.post(f"{API}/employees/", body, format="json")
    assert res.status_code in (400, 404), (code, res.status_code)
    assert not Employee.objects.filter(name_en="Intruder").exists(), code


def test_a_person_with_no_role_sees_nothing(org):
    client = client_for(person("nobody-here"), org)
    assert client.get(f"{API}/me/scope/").status_code == 403
    assert client.get(f"{API}/offices/tree/").status_code == 403
    assert client.get(f"{API}/employees/").status_code == 403
