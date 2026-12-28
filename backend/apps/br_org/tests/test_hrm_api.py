"""1.4 API: designations, employees, sections, gangs, logins. Permissions, office scope (404 outside), validation."""

from __future__ import annotations

import base64

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.br_comms.models import Delivery
from apps.br_org import services_hrm
from apps.br_org.models import BrRoleProfile, Employee, Gang, Office, Section
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import as_, get, manager_of, send
from apps.br_org.tests.test_scope import person
from core.accounts.models import User
from core.audit.models import AuditLog
from core.common.exceptions import ConflictError
from core.rbac.models import RoleAssignment

pytestmark = pytest.mark.django_db

OWN, MANAGE = "br.hrm.manage_own", "br.hrm.manage"


def results(res):
    return res.json()["results"]


def cml_gang(number="74") -> Gang:
    return Gang.objects.get(office__key="SSAE/WAY-CML", number=number)


# ---- permissions
def test_without_an_hrm_permission_every_route_is_403(org):
    nobody = manager_of(org, "SUBDIV-CML", "br.stock.view")
    gang = cml_gang()
    for path in ("/designations/", "/employees/", "/sections/", "/gangs/", f"/gangs/{gang.pk}/"):
        assert get(nobody, path).status_code == 403, path
    assert send(nobody, "post", "/employees/", {}).status_code == 403
    assert send(nobody, "post", "/users/", {}).status_code == 403


def test_a_store_in_charge_has_no_hrm_rights_unless_granted(org):
    assert get(as_(org, "SSAE-CML"), "/employees/").status_code == 403


def test_manage_own_reaches_own_office_only_and_cannot_write_designations_or_logins(org):
    own = manager_of(org, "SSAE/WAY-CML", OWN)
    assert {e["office"] for e in results(get(own, "/employees/"))} == {"SSAE/WAY-CML"}
    assert get(own, "/designations/").status_code == 200
    assert send(own, "post", "/designations/", {"code": "X", "name_bn": "x", "name_en": "x"}).status_code == 403
    assert send(own, "post", "/users/", {}).status_code == 403


# ---- designations
def test_designations_list_create_and_edit(org, admin):
    rows = results(get(admin, "/designations/"))
    assert len(rows) == 14 and {"code", "name_bn", "name_en", "staff_type"} <= rows[0].keys()
    made = send(
        admin, "post", "/designations/", {"code": "gm", "name_bn": "জিএম", "name_en": "GM", "staff_type": "OFFICER"}
    )
    assert made.status_code == 201 and made.json()["code"] == "GM"
    assert send(admin, "post", "/designations/", {"code": "GM", "name_bn": "x", "name_en": "x"}).status_code == 400
    pk = made.json()["id"]
    assert (
        send(admin, "patch", f"/designations/{pk}/", {"name_en": "General Manager"}).json()["name_en"]
        == "General Manager"
    )
    assert get(admin, f"/designations/{pk}/").status_code == 200
    assert get(admin, "/designations/?active=1").status_code == 200
    assert get(admin, "/designations/00000000-0000-0000-0000-000000000000/").status_code == 404


# ---- employees
def test_employee_create_read_edit_and_deactivate(org, admin):
    body = {"name_bn": "নতুন", "name_en": "New Mate", "designation": "MATE", "office": "SSAE/WAY-CML", "gang": "74",
            "mobile": "০১৭৬০০০০০০১", "email": "New.Mate@Example.com"}  # fmt: skip
    res = send(admin, "post", "/employees/", body)
    assert res.status_code == 201, res.json()
    row = res.json()
    assert (row["mobile"], row["email"], row["gang"], row["designation"], row["has_login"]) == (
        "01760000001", "new.mate@example.com", "74", "MATE", False,
    )  # fmt: skip
    assert send(admin, "post", "/employees/", {**body, "email": "other@example.com"}).status_code == 400  # same mobile
    pk = row["id"]
    edited = send(admin, "patch", f"/employees/{pk}/", {"name_en": "Renamed", "gang": None, "office": "SSAE/WAY-LKM"})
    assert edited.status_code == 200 and edited.json()["office"] == "SSAE/WAY-LKM" and edited.json()["gang"] is None
    assert send(admin, "patch", f"/employees/{pk}/", {"is_active": False}).json()["is_active"] is False
    assert get(admin, f"/employees/{pk}/").json()["name_en"] == "Renamed"
    assert send(admin, "post", "/employees/", {**body, "designation": "NOPE"}).status_code == 404
    assert send(admin, "post", "/employees/", {**body, "office": "NOPE"}).status_code == 404
    assert send(admin, "post", "/employees/", {**body, "mobile": "01760000002", "gang": "99"}).status_code == 404


def test_employee_filters_and_paging(org, admin):
    everyone = get(admin, "/employees/").json()
    assert everyone["count"] == Employee.objects.count() and "results" in everyone
    assert {e["office"] for e in results(get(admin, "/employees/?office=SSAE/WAY-LKM"))} == {"SSAE/WAY-LKM"}
    assert [e["name_en"] for e in results(get(admin, "/employees/?gang=74"))] == ["Abdul Karim"]
    assert [e["name_en"] for e in results(get(admin, "/employees/?q=01730000228"))] == ["Abdul Karim"]
    assert [e["name_en"] for e in results(get(admin, "/employees/?q=আব্দুল করিম"))] == ["Abdul Karim"]
    assert results(get(admin, "/employees/?designation=mate"))[0]["designation"] == "MATE"
    assert get(admin, "/employees/?active=0").json()["count"] == 0


def test_scope_an_office_hrm_holder_cannot_see_or_touch_another_offices_staff(org):
    lkm_user = manager_of(org, "SSAE/WAY-LKM", OWN)
    karim = Employee.objects.get(user__username="01730000228")  # Cumilla
    assert get(lkm_user, f"/employees/{karim.pk}/").status_code == 404
    assert send(lkm_user, "patch", f"/employees/{karim.pk}/", {"name_en": "Hacked"}).status_code == 404
    karim.refresh_from_db()
    assert karim.name_en == "Abdul Karim"
    assert "Abdul Karim" not in {e["name_en"] for e in results(get(lkm_user, "/employees/"))}
    assert get(lkm_user, "/employees/?office=SSAE/WAY-CML").json()["count"] == 0
    mine = {"name_bn": "x", "name_en": "Mine", "designation": "MATE", "office": "SSAE/WAY-LKM"}
    assert send(lkm_user, "post", "/employees/", mine).status_code == 201
    assert (
        send(lkm_user, "post", "/employees/", {**mine, "office": "SSAE/WAY-CML", "name_en": "Theirs"}).status_code
        == 404
    )
    assert not Employee.objects.filter(name_en="Theirs").exists()
    stranger = get(lkm_user, f"/employees/{karim.pk}/")
    missing = get(lkm_user, "/employees/00000000-0000-0000-0000-000000000000/")
    assert stranger.json()["error"]["message"] == missing.json()["error"]["message"]


def test_scope_an_ssae_of_another_office_cannot_edit_cumilla_gangs(org):
    other_ssae = manager_of(org, "SSAE/WAY-LKM", OWN)  # a Laksam store in-charge granted manage_own
    gang, section = cml_gang(), Section.objects.get(office__key="SSAE/WAY-CML", name_en="Laksam – Cumilla")
    assert get(other_ssae, f"/gangs/{gang.pk}/").status_code == 404
    assert send(other_ssae, "patch", f"/gangs/{gang.pk}/", {"wayman_count": 99}).status_code == 404
    assert send(other_ssae, "post", "/gangs/", {"section": str(section.pk), "number": "90"}).status_code == 404
    assert send(other_ssae, "patch", f"/sections/{section.pk}/", {"name_en": "Hacked"}).status_code == 404
    assert get(other_ssae, f"/sections/{section.pk}/").status_code == 404
    gang.refresh_from_db()
    assert gang.wayman_count == 9 and not Gang.objects.filter(number="90").exists()
    assert results(get(other_ssae, "/gangs/")) == [] and results(get(other_ssae, "/sections/")) == []


def test_the_cumilla_store_in_charge_with_manage_own_can_manage_the_cumilla_gangs(org):
    own = manager_of(org, "SSAE/WAY-CML", OWN)
    gang = cml_gang("75")
    assert {g["number"] for g in results(get(own, "/gangs/"))} == {"74", "75", "76", "77"}
    res = send(own, "patch", f"/gangs/{gang.pk}/", {"wayman_count": 11})
    assert res.status_code == 200 and res.json()["wayman_count"] == 11


def test_a_regional_hrm_manager_reaches_every_store_below(org):
    zone = manager_of(org, "SUBDIV-CML", MANAGE)
    assert {e["office"] for e in results(get(zone, "/employees/?page_size=100"))} <= {
        "SUBDIV-CML",
        "SSAE/WAY-CML",
        "SSAE/WAY-LKM",
    }
    assert (
        send(
            zone,
            "post",
            "/employees/",
            {"name_bn": "x", "name_en": "Z", "designation": "MATE", "office": "SSAE/WAY-LKM"},
        ).status_code
        == 201
    )
    assert (
        send(
            zone,
            "post",
            "/employees/",
            {"name_bn": "x", "name_en": "Z2", "designation": "MATE", "office": "SSAE/WAY-DA"},
        ).status_code
        == 404
    )


# ---- sections and gangs
def test_section_and_gang_crud(org, admin):
    sec = send(
        admin,
        "post",
        "/sections/",
        {"office": "SSAE/WAY-LKM", "name_bn": "সেকশন", "name_en": "New section", "km_from": "1", "km_to": "9"},
    )
    assert sec.status_code == 201 and sec.json()["office"] == "SSAE/WAY-LKM"
    sid = sec.json()["id"]
    gang = send(admin, "post", "/gangs/", {"section": sid, "number": "৫৫", "mate_count": 1, "wayman_count": 4})
    assert gang.status_code == 201 and gang.json()["number"] == "55" and gang.json()["office"] == "SSAE/WAY-LKM"
    assert send(admin, "post", "/gangs/", {"section": sid, "number": "55"}).status_code == 400
    gid = gang.json()["id"]
    assert send(admin, "patch", f"/gangs/{gid}/", {"keyman_count": 2}).json()["keyman_count"] == 2
    assert send(admin, "patch", f"/sections/{sid}/", {"name_en": "Renamed"}).json()["name_en"] == "Renamed"
    assert get(admin, f"/gangs/{gid}/").status_code == 200 and get(admin, f"/sections/{sid}/").status_code == 200
    assert {g["number"] for g in results(get(admin, "/gangs/?office=SSAE/WAY-CML"))} == {"74", "75", "76", "77"}
    assert [g["number"] for g in results(get(admin, f"/gangs/?section={sid}"))] == ["55"]
    assert {s["office"] for s in results(get(admin, "/sections/?office=SSAE/WAY-CML"))} == {"SSAE/WAY-CML"}
    other_section = found(Section.objects.filter(office__key="SSAE/WAY-CML").first())
    assert send(admin, "patch", f"/gangs/{gid}/", {"section": str(other_section.pk)}).status_code == 400
    assert send(admin, "post", "/gangs/", {"number": "1"}).status_code == 404


# ---- logins
@pytest.fixture
def staff(org, admin):
    body = {"name_bn": "কর্মী", "name_en": "Staff Member", "designation": "OPERATOR", "office": "SSAE/WAY-LKM"}
    return send(
        admin, "post", "/employees/", {**body, "email": "staff.member@example.com", "mobile": "01760000077"}
    ).json()


def test_create_a_login_assign_roles_and_send_the_link(org, admin, staff, recorder):
    res = send(admin, "post", "/users/", {"employee": staff["id"], "roles": ["SK-LKM"]})
    assert res.status_code == 201
    body = res.json()
    assert body["username"] == "staff.member" and body["link_sent"] is True
    user = User.objects.get(pk=body["user_id"])
    assert {a.role.code for a in RoleAssignment.objects.filter(user=user, is_active=True)} == {"SK-LKM"}
    assert [who for who, _ in recorder.sent] == ["staff.member"]
    assert get(admin, f"/employees/{staff['id']}/").json()["has_login"] is True
    assert send(admin, "post", "/users/", {"employee": staff["id"], "roles": ["SK-LKM"]}).status_code == 409


def test_a_login_needs_valid_input_and_roles_in_scope(org, admin, staff, recorder):
    assert send(admin, "post", "/users/", {"employee": staff["id"], "roles": []}).status_code == 400
    assert send(admin, "post", "/users/", {"roles": ["SK-LKM"]}).status_code == 400
    assert send(admin, "post", "/users/", {"employee": staff["id"], "roles": ["NO-SUCH-ROLE"]}).status_code == 404
    zone = manager_of(org, "SSAE/WAY-LKM", MANAGE)
    assert (
        send(zone, "post", "/users/", {"employee": staff["id"], "roles": ["SK-CML"]}).status_code == 404
    )  # another store's role
    assert not User.objects.filter(username="staff.member").exists()
    karim = Employee.objects.get(user__username="01730000228")
    assert (
        send(zone, "post", "/users/", {"employee": str(karim.pk), "roles": ["SK-LKM"]}).status_code == 404
    )  # not their staff


def test_reset_and_deactivate_a_login_respect_scope(org, admin, staff, recorder):
    uid = send(admin, "post", "/users/", {"employee": staff["id"], "roles": ["SK-LKM"]}).json()["user_id"]
    recorder.sent.clear()
    assert send(admin, "post", f"/users/{uid}/reset/").json() == {"link_sent": True}
    assert len(recorder.sent) == 1
    outsider = manager_of(org, "SSAE/WAY-CML", MANAGE)
    assert send(outsider, "post", f"/users/{uid}/reset/").status_code == 404
    assert send(outsider, "post", f"/users/{uid}/deactivate/").status_code == 404
    insider = manager_of(org, "SSAE/WAY-LKM", MANAGE)
    res = send(insider, "post", f"/users/{uid}/deactivate/")
    assert res.status_code == 200 and res.json()["is_active"] is False
    assert send(insider, "post", f"/users/{uid}/reset/").status_code == 409
    assert send(admin, "post", "/users/00000000-0000-0000-0000-000000000000/reset/").status_code == 404


def test_a_person_who_changes_post_gets_the_new_roles_and_loses_the_old(org, admin, staff, recorder):
    """D-BR-109: a transfer to another store, on the same login."""
    uid = send(admin, "post", "/users/", {"employee": staff["id"], "roles": ["SK-LKM"]}).json()["user_id"]
    user = User.objects.get(pk=uid)
    assert send(admin, "put", f"/users/{uid}/roles/", {"roles": ["SK-CML", "SSAE-CML"]}).json() == {
        "roles": ["SK-CML", "SSAE-CML"]
    }
    held = RoleAssignment.objects.filter(user=user, is_active=True).values_list("role__code", flat=True)
    assert sorted(held) == ["SK-CML", "SSAE-CML"]
    assert RoleAssignment.objects.filter(user=user, is_active=False, role__code="SK-LKM").count() == 1  # kept, revoked
    assert AuditLog.objects.filter(action="br_org.login.roles").count() == 1
    assert Delivery.objects.filter(event_code="br.role.assigned", recipient=user, channel="IN_APP").count() == 2
    send(
        admin, "put", f"/users/{uid}/roles/", {"roles": ["SK-CML", "SSAE-CML"]}
    )  # nothing new: nothing written or told
    assert AuditLog.objects.filter(action="br_org.login.roles").count() == 1
    assert send(admin, "put", f"/users/{uid}/roles/", {"roles": []}).status_code == 400
    assert send(admin, "put", f"/users/{uid}/roles/", {"roles": ["NO-SUCH"]}).status_code == 404


def test_roles_are_changed_only_inside_the_reach_of_the_caller(org, admin, staff, recorder):
    uid = send(admin, "post", "/users/", {"employee": staff["id"], "roles": ["SK-LKM", "SK-CML"]}).json()["user_id"]
    outsider = manager_of(org, "SSAE/WAY-CML", MANAGE)
    assert send(outsider, "put", f"/users/{uid}/roles/", {"roles": ["SK-CML"]}).status_code == 404
    insider = manager_of(org, "SSAE/WAY-LKM", MANAGE)
    assert send(insider, "put", f"/users/{uid}/roles/", {"roles": ["SSAE-CML"]}).status_code == 404
    taken = send(insider, "put", f"/users/{uid}/roles/", {"roles": ["SSAE-LKM"]})  # SK-CML is not theirs to take
    assert taken.status_code == 409 and taken.json()["error"]["code"] == "role_out_of_reach"
    assert (
        send(manager_of(org, "SSAE/WAY-LKM", OWN), "put", f"/users/{uid}/roles/", {"roles": ["SK-LKM"]}).status_code
        == 403
    )


def test_a_locked_login_is_opened_again_with_its_roles(org, admin, staff, recorder):
    uid = send(admin, "post", "/users/", {"employee": staff["id"], "roles": ["SK-LKM"]}).json()["user_id"]
    send(admin, "post", f"/users/{uid}/deactivate/")
    assert send(admin, "put", f"/users/{uid}/roles/", {"roles": ["SK-CML"]}).status_code == 409
    assert send(manager_of(org, "SSAE/WAY-CML", MANAGE), "post", f"/users/{uid}/activate/").status_code == 404
    assert send(admin, "post", f"/users/{uid}/activate/").json()["is_active"] is True
    assert RoleAssignment.objects.filter(user_id=uid, is_active=True, role__code="SK-LKM").exists()


def test_nobody_locks_or_changes_their_own_login(org, admin):
    boss = User.objects.get(username="br.admin")
    employee = Employee.objects.get(user=boss)
    for work in (
        lambda: services_hrm.deactivate_login(employee, actor=boss),
        lambda: services_hrm.change_roles(employee, [], reach=Office.objects.all(), actor=boss),
    ):
        with pytest.raises(ConflictError):
            work()
    boss.refresh_from_db()
    assert boss.is_active


def test_an_unlinked_profile_set_is_not_needed_for_a_login(org):
    assert BrRoleProfile.objects.filter(role__code="SK-LKM").count() == 1 and person("x")


# ---- 1.6: roles on the user list, role-type and login filters
def test_the_employee_list_shows_each_persons_roles(org, admin):
    rows = {e["username"]: e for e in results(get(admin, "/employees/?page_size=100")) if e["username"]}
    assert [r["code"] for r in rows["aen.cml"]["roles"]] == ["AEN-CML"]
    assert rows["aen.cml"]["roles"][0]["role_type"] == "MONITORING"
    assert rows["sk.cml"]["roles"][0] == {"code": "SK-CML", "role_type": "END_USER", "office": "SSAE/WAY-CML"}
    nobody = list(results(get(admin, "/employees/?login=0&page_size=100")))
    assert all(e["roles"] == [] and not e["has_login"] for e in nobody)


def test_filter_by_role_type_and_login(org, admin):
    monitoring = {e["username"] for e in results(get(admin, "/employees/?role_type=monitoring&page_size=100"))}
    assert {"aen.cml", "den1.ctg", "ce.east"} <= monitoring and "sk.cml" not in monitoring
    end_users = {e["username"] for e in results(get(admin, "/employees/?role_type=END_USER&page_size=100"))}
    assert {"sk.cml", "ssae.lkm"} <= end_users and "aen.cml" not in end_users
    with_login = get(admin, "/employees/?login=1&page_size=100").json()["count"]
    assert with_login == 11
    send(
        admin,
        "post",
        "/employees/",
        {"name_bn": "x", "name_en": "No Login", "designation": "MATE", "office": "SSAE/WAY-CML"},
    )
    assert get(admin, "/employees/?login=0").json()["count"] == 1


# ---- photo and signature (D-BR-093)
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def picture(client, employee, kind="signature", name="s.png", data=PNG):
    return client.post(
        f"/api/v1/br/employees/{employee.pk}/{kind}/", {"file": SimpleUploadedFile(name, data)}, format="multipart"
    )


def test_a_manager_sets_and_clears_a_photo_and_a_signature(org, admin):
    man = found(Employee.objects.filter(office__key="SSAE/WAY-CML").first())
    for kind in ("photo", "signature"):
        res = picture(admin, man, kind)
        assert res.status_code == 200, res.json()
        assert res.json()[f"{kind}_id"]
    man.refresh_from_db()
    assert (
        man.photo_id != man.signature_id and AuditLog.objects.filter(action="br_org.employee.picture_set").count() == 2
    )
    assert admin.get(f"/api/v1/attachments/{man.signature_id}/download-url/").status_code == 200
    gone = admin.delete(f"/api/v1/br/employees/{man.pk}/photo/")
    assert gone.status_code == 200 and gone.json()["photo_id"] is None and gone.json()["signature_id"]
    assert picture(admin, man, "passport").status_code == 404


def test_only_a_small_picture_is_accepted(org, admin):
    man = found(Employee.objects.filter(office__key="SSAE/WAY-CML").first())
    assert picture(admin, man, name="s.pdf", data=b"%PDF-1.4 x").status_code == 400
    assert picture(admin, man, data=PNG + b"0" * 1024 * 1024).status_code == 400
    assert admin.post(f"/api/v1/br/employees/{man.pk}/photo/", {}, format="multipart").status_code == 400
    man.refresh_from_db()
    assert man.signature_id is None and man.photo_id is None


def test_a_signature_is_closed_to_people_who_do_not_manage_users(org, admin):
    man = found(Employee.objects.filter(office__key="SSAE/WAY-CML").first())
    made = picture(admin, man).json()["signature_id"]
    own = manager_of(org, "SSAE/WAY-CML", OWN, "files.attachment.view", "files.attachment.upload")
    assert picture(own, man).status_code == 403
    assert own.get(f"/api/v1/attachments/{made}/download-url/").status_code == 404
    listed = own.get(f"/api/v1/attachments/?owner_type=br_org.employee&owner_id={man.pk}")
    assert listed.status_code == 404
    other = manager_of(org, "SSAE/WAY-LKM", MANAGE, "files.attachment.view", "files.attachment.upload")
    assert picture(other, man).status_code == 404
