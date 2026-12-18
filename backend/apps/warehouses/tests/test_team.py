"""The warehouse team (4.2): read from the role assignments, grouped by role."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.warehouses import selectors
from core.organizations.tests.fixtures import client_for, grant
from core.rbac import services
from core.rbac.models import RoleAssignment

pytestmark = pytest.mark.django_db

VIEW = "warehouses.warehouse.view"


@pytest.fixture
def roles(org):
    def role(code, scope="WAREHOUSES"):
        return services.create_role(
            None, org, {"code": code, "name_en": code.title(), "default_scope_type": scope, "permissions": [VIEW]}
        )

    return role("KEEPER"), role("SUPERVISOR"), role("ADMINISH", "ORGANIZATION")


@pytest.fixture
def unit(make_unit):
    return make_unit("HO", "Head Office")


@pytest.fixture
def wh_a(make_warehouse, unit):
    return make_warehouse("WH-A", org_unit=unit.pk)


@pytest.fixture
def wh_b(make_warehouse):
    return make_warehouse("WH-B")


def member(two_orgs, org, name):
    user = two_orgs.new_user(username=name, display_name=name.title())
    grant(user, org, [], "NONE")
    return user


def test_the_team_is_grouped_by_role_and_follows_the_scopes(actor, org, two_orgs, roles, wh_a, wh_b, unit):
    keeper, supervisor, _admin = roles
    abul, moinal, sumi, nazrul = (member(two_orgs, org, n) for n in ("abul", "moinal", "sumi", "nazrul"))
    for user in (abul, moinal):
        services.assign_role(
            actor, org, {"user": user.pk, "role": keeper.pk, "scope_mode": "WAREHOUSES", "warehouses": [wh_a.pk]}
        )
    services.assign_role(
        actor,
        org,
        {"user": sumi.pk, "role": supervisor.pk, "scope_mode": "WAREHOUSES", "warehouses": [wh_a.pk, wh_b.pk]},
    )
    services.assign_role(
        actor, org, {"user": nazrul.pk, "role": keeper.pk, "scope_mode": "ORG_UNIT", "org_unit": unit.pk}
    )
    team = selectors.team(org, wh_a)
    by_role = {g["role"]["code"]: [m["username"] for m in g["members"]] for g in team}
    assert by_role == {"KEEPER": ["abul", "moinal", "nazrul"], "SUPERVISOR": ["sumi"]}
    assert {g["role"]["code"]: [m["username"] for m in g["members"]] for g in selectors.team(org, wh_b)} == {
        "SUPERVISOR": ["sumi"]
    }
    member_row = team[0]["members"][0]
    assert member_row["display_name"] == "Abul" and member_row["scope_mode"] == "WAREHOUSES"


def test_whole_organization_holders_are_listed_only_when_asked(actor, org, two_orgs, roles, wh_a):
    _keeper, _supervisor, admin = roles
    boss = member(two_orgs, org, "boss")
    services.assign_role(actor, org, {"user": boss.pk, "role": admin.pk, "scope_mode": "ORGANIZATION"})
    assert selectors.team(org, wh_a) == []
    wide = selectors.team(org, wh_a, include_organization_wide=True)
    assert [m["username"] for m in wide[0]["members"]] == ["boss"]


def test_revoked_expired_and_future_assignments_and_inactive_people_are_not_on_the_team(
    actor, org, two_orgs, roles, wh_a
):
    keeper, *_ = roles
    today = timezone.localdate()
    people = {n: member(two_orgs, org, n) for n in ("revoked", "expired", "future", "inactive", "current")}
    made = {}
    for name, user in people.items():
        dates = {
            "expired": {"valid_to": today - timedelta(days=1)},
            "future": {"valid_from": today + timedelta(days=1)},
        }
        made[name] = services.assign_role(
            actor, org,
            {
                "user": user.pk, "role": keeper.pk, "scope_mode": "WAREHOUSES", "warehouses": [wh_a.pk],
                **dates.get(name, {}),
            },
        )  # fmt: skip
    services.revoke_assignment(actor, made["revoked"])
    people["inactive"].is_active = False
    people["inactive"].save()
    assert [m["username"] for g in selectors.team(org, wh_a) for m in g["members"]] == ["current"]
    assert RoleAssignment.objects.filter(is_active=True).count() >= 4


def test_a_deactivated_role_has_no_team(actor, org, two_orgs, roles, wh_a):
    keeper, *_ = roles
    services.assign_role(
        actor,
        org,
        {
            "user": member(two_orgs, org, "abul").pk,
            "role": keeper.pk,
            "scope_mode": "WAREHOUSES",
            "warehouses": [wh_a.pk],
        },
    )
    services.set_role_active(actor, keeper, False)
    assert selectors.team(org, wh_a) == []


def test_team_endpoint(two_orgs, org, actor, roles, wh_a, wh_b):
    keeper, *_ = roles
    services.assign_role(
        actor,
        org,
        {
            "user": member(two_orgs, org, "abul").pk,
            "role": keeper.pk,
            "scope_mode": "WAREHOUSES",
            "warehouses": [wh_a.pk],
        },
    )
    url = reverse("warehouse-team", kwargs={"pk": wh_a.pk})
    body = two_orgs.a.client.get(url)
    assert body.status_code == 200
    group = body.json()[0]
    assert group["role"]["code"] == "KEEPER" and group["members"][0]["username"] == "abul"
    assert two_orgs.a.client.get(url, {"include_organization_wide": "1"}).status_code == 200
    assert two_orgs.nobody(org).get(url).status_code == 403
    scoped = two_orgs.new_user()
    grant(scoped, org, [VIEW], "WAREHOUSES", default_warehouses=[wh_b.pk])
    assert client_for(scoped, org).get(url).status_code == 404  # WH-A is outside their list
    assert client_for(scoped, org).get(reverse("warehouse-team", kwargs={"pk": wh_b.pk})).status_code == 200
    assert (
        two_orgs.a.client.get(
            reverse("warehouse-team", kwargs={"pk": "00000000-0000-0000-0000-000000000000"})
        ).status_code
        == 404
    )


@pytest.mark.parametrize("flag", ["include_organization_wide"])
def test_team_flag_must_be_a_yes_or_no(two_orgs, wh_a, flag):
    url = reverse("warehouse-team", kwargs={"pk": wh_a.pk})
    for good in ("1", "0", "true", "false", "TRUE", ""):
        assert two_orgs.a.client.get(url, {flag: good}).status_code == 200, good
    bad = two_orgs.a.client.get(url, {flag: "garbage"})
    assert bad.status_code == 400
    assert bad.json()["error"]["details"][0]["field"] == flag


def test_location_tree_flag_must_be_a_yes_or_no(two_orgs, wh_a):
    url = reverse("warehouse-locations", kwargs={"pk": wh_a.pk})
    assert two_orgs.a.client.get(url, {"include_inactive": "1"}).status_code == 200
    bad = two_orgs.a.client.get(url, {"include_inactive": "maybe"})
    assert bad.status_code == 400
    assert bad.json()["error"]["details"][0]["field"] == "include_inactive"
