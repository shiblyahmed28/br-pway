"""12.3: acting persons and the one answer to "who holds this post"."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from django.utils import timezone

from apps.br_org import holders, selectors, services_acting, services_hrm
from apps.br_org.models import ActingAssignment, BrRoleProfile, Designation, Employee, Office
from apps.br_org.tests.test_api import error_code, get, send
from apps.br_org.tests.test_scope import holder, office
from core.audit.models import AuditLog
from core.common.exceptions import ConflictError, PermissionDeniedError, ValidationFailed
from core.organizations.tests.fixtures import client_for
from core.rbac import selectors as rbac
from core.rbac.models import RoleAssignment

pytestmark = pytest.mark.django_db


def day(offset: int = 0) -> date:
    return timezone.localdate() + timedelta(days=offset)


def employee(org, user, key: str, name_bn: str, mobile: str) -> Employee:
    return Employee.objects.create(
        organization=org, user=user, office=office(org, key), name_bn=name_bn, name_en=user.username, mobile=mobile,
        designation=Designation.objects.get(organization=org, code="SSAE/WAY"), staff_type="OFFICER",
    )  # fmt: skip


class People:
    """Feni has nobody in the demo, so every person here is made by the test."""

    def __init__(self, org):
        self.org = org
        RoleAssignment.objects.filter(role__code__in=("SSAE-FNI", "SK-FNI", "AEN-FNI", "SAEN-FNI")).update(
            is_active=False
        )
        self.store, self.sub = office(org, "SSAE/WAY-FNI"), office(org, "SUBDIV-FNI")
        self.ssae, self.keeper = holder(org, "SSAE-FNI"), holder(org, "SK-FNI")
        self.aen, self.den = holder(org, "AEN-FNI"), holder(org, "DEN1-CTG")
        self.other = holder(org, "SSAE-LKM")
        employee(org, self.ssae, "SSAE/WAY-FNI", "করিম", "01711900001")
        employee(org, self.keeper, "SSAE/WAY-FNI", "রহিমা", "01711900002")
        employee(org, self.aen, "SUBDIV-FNI", "হাসান", "01711900003")
        employee(org, self.other, "SSAE/WAY-LKM", "সেলিম", "01711900004")
        self.admin = holder(org, "BR-ADMIN")

    def name(self, actor=None, person=None, post="SSAE", where=None, start=0, end=5, reason="ছুটি"):
        return services_acting.name_acting(
            actor or self.admin, where or self.store, post, person or self.other,
            starts_on=day(start), ends_on=day(end), reason=reason,
        )  # fmt: skip


@pytest.fixture
def p(org):
    return People(org)


# ---------------------------------------------------------------- holders
def test_the_holder_of_a_post_and_who_acts_for_them(p):
    assert holders.holders(p.store, "SSAE") == [p.ssae]
    p.name()
    assert holders.holders(p.store, "SSAE") == [p.other]
    assert holders.regular(p.store, "SSAE") == [p.ssae]  # the post is still theirs
    assert holders.holders(p.store, "SK") == [p.keeper]  # nobody else changed


def test_the_dates_decide(p):
    p.name(start=2, end=4)
    now = timezone.now()
    at = {n: holders.holders(p.store, "SSAE", now + timedelta(days=n)) for n in (1, 2, 4, 5)}
    assert at == {1: [p.ssae], 2: [p.other], 4: [p.other], 5: [p.ssae]}


def test_a_moment_in_the_past_keeps_its_answer_after_the_acting_time_ended(p):
    acting = p.name()
    then = timezone.now()
    services_acting.end_acting(p.admin, p.org, acting.pk)
    assert holders.holders(p.store, "SSAE") == [p.ssae]
    assert holders.holders(p.store, "SSAE", then) == [p.other]


def test_a_store_without_a_keeper_is_kept_by_its_in_charge(p):
    RoleAssignment.objects.filter(user=p.keeper).update(is_active=False)
    assert not holders.has_keeper(p.store)
    assert holders.holders(p.store, "SK") == [p.ssae]
    p.name()
    assert holders.holders(p.store, "SK") == [p.other]  # also when somebody acts for the In-Charge


def test_the_in_charge_has_every_work_right_of_the_keeper(org):
    profiles = BrRoleProfile.objects.filter(office=office(org, "SSAE/WAY-FNI"))
    rights = {p.post: set(rbac.role_permission_codes(p.role)) for p in profiles}
    assert rights["SK"] - rights["SSAE"] == set()


def test_the_posts_of_a_person_now(p):
    p.name()
    posts = {(x.office.key, x.post) for x in holders.posts_now(p.other, p.org)}
    assert posts == {("SSAE/WAY-LKM", "SSAE"), ("SSAE/WAY-FNI", "SSAE")}
    assert holders.posts_now(p.ssae, p.org) == []


# ---------------------------------------------------------------- naming
def test_the_acting_person_gets_the_rights_for_those_days_only(p):
    acting = p.name(start=1, end=3)
    assert acting.absent == p.ssae
    assert (acting.assignment.valid_from, acting.assignment.valid_to) == (day(1), day(3))
    assert "br.store.approve" in rbac.role_permission_codes(acting.assignment.role)
    assert not rbac.effective_scope(p.other, p.org, "br.store.approve").warehouse_ids & {p.store.warehouse_id}
    p.name(post="AEN", where=p.sub, start=0, end=0)
    assert p.store.warehouse_id in rbac.effective_scope(p.other, p.org, "br.opening.approve").warehouse_ids
    assert AuditLog.objects.filter(action="br_org.acting.named").count() == 2


def test_the_own_post_of_the_acting_person_comes_first(p):
    """The page header names the first role: a person who acts for Cumilla is still the In-Charge of Laksam."""
    own = [r.role.code for r in selectors.user_profiles(p.other, p.org)]
    p.name(start=0, end=1)
    now = [r.role.code for r in selectors.user_profiles(p.other, p.org)]
    assert now[: len(own)] == own and now[len(own) :] == [f"SSAE-{p.store.display_code}"]


def test_the_admin_and_the_officer_one_level_up_may_name_and_nobody_else(p):
    p.name(actor=p.aen, start=0, end=1)  # the AEN for a store under the sub-division
    p.name(actor=p.den, post="AEN", where=p.sub, start=0, end=1)  # the DEN for the AEN
    for actor, where, post in (
        (p.den, p.store, "SSAE"),  # two levels up
        (p.ssae, p.store, "SSAE"),  # their own post
        (p.keeper, p.store, "SSAE"),
        (p.aen, p.sub, "AEN"),
    ):
        with pytest.raises(PermissionDeniedError):
            p.name(actor=actor, where=where, post=post, start=3, end=4)


def test_who_acts_for_the_aen_names_like_the_aen(p):
    p.name(post="AEN", where=p.sub)
    assert services_acting.may_name(p.other, p.store) and not services_acting.may_name(p.aen, p.store)


@pytest.mark.parametrize(("start", "end"), [(0, 5), (5, 9), (3, 3), (-0, 20)])
def test_no_two_people_act_for_one_post_on_one_day(p, start, end):
    p.name(start=2, end=5)
    with pytest.raises(ConflictError) as error:
        p.name(person=p.aen, start=start, end=end)
    assert error.value.code == "overlap"


def test_the_days_before_and_after_are_free(p):
    p.name(start=2, end=5)
    p.name(person=p.aen, start=0, end=1)
    p.name(person=p.aen, start=6, end=8)
    assert ActingAssignment.objects.count() == 3


def test_what_is_refused(p):
    cases: list[tuple[dict, type[Exception]]] = [
        ({"start": -1}, ValidationFailed),
        ({"start": 3, "end": 2}, ValidationFailed),
        ({"reason": "  "}, ValidationFailed),
        ({"person": p.ssae}, ValidationFailed),  # holds the post already
        ({"person": p.den}, ValidationFailed),  # no employee record behind the login
        ({"post": "SK"}, ValidationFailed),
        ({"post": "DEN"}, ValidationFailed),  # not a post of this office
    ]
    for case, error in cases:
        with pytest.raises(error):
            p.name(**case)
    assert not ActingAssignment.objects.exists()


def test_ending_early_gives_the_post_back_and_keeps_the_row(p):
    acting = p.name()
    services_acting.end_acting(p.admin, p.org, acting.pk)
    acting.refresh_from_db()
    assert acting.ended_at is not None and not acting.assignment.is_active
    assert holders.holders(p.store, "SSAE") == [p.ssae]
    with pytest.raises(ConflictError):
        services_acting.end_acting(p.admin, p.org, acting.pk)
    p.name(person=p.aen)  # the days are free again


def test_changing_the_roles_of_a_person_leaves_the_post_they_act_for(p):
    p.name()
    person = Employee.objects.get(user=p.other)
    profile = BrRoleProfile.objects.get(role__code="SSAE-LKM")
    services_hrm.change_roles(person, [profile], reach=Office.objects.all(), actor=p.admin)
    assert holders.holders(p.store, "SSAE") == [p.other]
    assert RoleAssignment.objects.filter(user=p.other, br_acting__isnull=False, is_active=True).exists()


# ---------------------------------------------------------------- API
BODY = {"office": "SSAE/WAY-FNI", "post": "SSAE", "reason": "ছুটি"}


def body(p, **more):
    return {**BODY, "person": str(p.other.pk), "starts_on": str(day()), "ends_on": str(day(3)), **more}


def test_the_officer_names_lists_and_ends_through_the_api(org, p):
    admin = client_for(p.admin, org)
    options = get(admin, "/acting/options/").json()
    names = {"office_name_bn": "SSAE/WAY-ফেনী", "office_name_en": "SSAE/WAY-Feni"}
    assert {"office": "SSAE/WAY-FNI", "post": "SSAE", **names} in options["posts"]
    assert str(p.other.pk) in {x["id"] for x in options["people"]}
    res = send(admin, "post", "/acting/", body(p))
    assert res.status_code == 201, res.content
    row = res.json()
    assert (row["person_bn"], row["absent_bn"], row["state"], row["may_end"]) == ("সেলিম", "করিম", "NOW", True)
    assert [x["id"] for x in get(client_for(p.aen, org), "/acting/").json()] == [row["id"]]
    res = send(client_for(p.aen, org), "post", f"/acting/{row['id']}/end/")
    assert res.status_code == 200 and res.json()["state"] == "OVER"


def test_the_api_keeps_scope_and_rights(org, p):
    aen, keeper = client_for(p.aen, org), client_for(p.keeper, org)
    far = client_for(holder(org, "AEN-RB"), org)
    assert send(keeper, "post", "/acting/", body(p)).status_code == 403
    assert get(keeper, "/acting/options/").status_code == 403
    assert send(far, "post", "/acting/", body(p)).status_code == 404  # not their office
    assert send(aen, "post", "/acting/", body(p)).status_code == 400  # a person of an office they do not see
    row = send(client_for(p.admin, org), "post", "/acting/", body(p)).json()
    assert get(far, "/acting/").json() == []
    assert send(far, "post", f"/acting/{row['id']}/end/").status_code == 403
    assert send(keeper, "post", f"/acting/{row['id']}/end/").status_code == 403
    assert error_code(send(client_for(p.admin, org), "post", "/acting/", body(p))) == "overlap"


def test_the_posts_offered_to_an_officer_are_those_one_level_down(org, p):
    posts = get(client_for(p.den, org), "/acting/options/").json()["posts"]
    assert posts and {x["post"] for x in posts} <= {"AEN", "SAEN"}
