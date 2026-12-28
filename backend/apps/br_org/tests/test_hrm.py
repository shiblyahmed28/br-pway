"""1.4: designations, employees, sections, gangs, logins, CSV import and the demo seed (services level)."""

from __future__ import annotations

import logging
from itertools import count

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.br_login import services_password
from apps.br_login.models import LoginAccount
from apps.br_org import services, services_hrm
from apps.br_org.models import BrRoleProfile, Designation, Employee, Gang, Office, Section
from apps.br_org.phone import international, normalise_mobile
from apps.br_org.tests.found import found
from apps.br_org.tests.test_scope import office, person
from core.accounts.models import User
from core.common.exceptions import ConflictError, ValidationFailed
from core.rbac import selectors as rbac_selectors
from core.rbac.models import RoleAssignment

pytestmark = pytest.mark.django_db


@pytest.fixture
def boss(org):
    user = person("hrm-boss")
    user.is_super_admin = True
    user.save()
    return user


def designation(org, code="MATE") -> Designation:
    return Designation.objects.get(organization=org, code=code)


_n = count(1_000)


def new_employee(org, boss, key="SSAE/WAY-LKM", name="Test Person", **kw) -> Employee:
    kw.setdefault("designation", designation(org))
    kw.setdefault("mobile", f"0176555{next(_n)}")  # everybody who may get a login has one
    return services_hrm.create_employee(name_bn="পরীক্ষা", name_en=name, office=office(org, key), actor=boss, **kw)


# ---- phone numbers
@pytest.mark.parametrize(
    "raw",
    ["01730000228", "+8801730000228", "8801730000228", "+880 1730-000228", " 01730 000228 ", "০১৭৩০০০০২২৮"],
)
def test_every_way_of_writing_a_mobile_gives_one_form(raw):
    assert normalise_mobile(raw) == "01730000228"
    assert international("01730000228") == "+8801730000228"


@pytest.mark.parametrize(
    "raw", ["", "0173000022", "017300002288", "01230000228", "+8801230000228", "abc", "+8801730000"]
)
def test_bad_mobiles_are_none(raw):
    assert normalise_mobile(raw) is None


# ---- designations
def test_designations_are_seeded(org):
    assert Designation.objects.filter(organization=org).count() == 14
    assert {
        "DG",
        "ADG",
        "CE",
        "ACE",
        "DEN",
        "SAEN",
        "AEN",
        "SSAE/WAY",
        "SAE/WAY",
        "UDA",
        "OPERATOR",
        "MATE",
        "KEYMAN",
        "WAYMAN",
    } == set(Designation.objects.filter(organization=org).values_list("code", flat=True))
    assert designation(org, "MATE").staff_type == "MATE"


def test_designation_create_and_update(org, boss):
    created = services_hrm.create_designation(
        code="gm", name_bn="জিএম", name_en="General Manager", staff_type="OFFICER", actor=boss
    )
    assert created.code == "GM"
    with pytest.raises(ValidationFailed):
        services_hrm.create_designation(code="GM", name_bn="x", name_en="x")
    with pytest.raises(ValidationFailed):
        services_hrm.create_designation(code="bad code!", name_bn="x", name_en="x")
    with pytest.raises(ValidationFailed):
        services_hrm.create_designation(code="X1", name_bn="", name_en="x")
    with pytest.raises(ValidationFailed):
        services_hrm.create_designation(code="X1", name_bn="x", name_en="x", staff_type="BOSS")
    assert services_hrm.update_designation(created, name_en="GM (Rail)", is_active=False, actor=boss).is_active is False
    with pytest.raises(ValidationFailed):
        services_hrm.update_designation(created, code="NEW")
    with pytest.raises(ValidationFailed):
        services_hrm.update_designation(created, name_en="")


# ---- employees
def test_an_employee_gets_a_normalised_mobile_and_defaults(org, boss):
    e = new_employee(org, boss, mobile="০১৭৪০০০০৯৯১", email="  Some.One@Example.COM ")
    assert (e.mobile, e.email, e.staff_type, e.otp_channel_pref, e.is_active) == (
        "01740000991", "some.one@example.com", "MATE", "email", True,
    )  # fmt: skip
    only_mobile = new_employee(org, boss, name="B", mobile="01740000992")
    assert only_mobile.otp_channel_pref == "sms"
    nothing = new_employee(org, boss, name="C", mobile="")
    assert nothing.otp_channel_pref == "none" and nothing.mobile is None and nothing.employee_no is None


def test_a_duplicate_mobile_is_refused_whatever_the_format(org, boss):
    new_employee(org, boss, mobile="01740000993")
    for raw in ("01740000993", "+8801740000993", "০১৭৪০০০০৯৯৩"):
        with pytest.raises(ValidationFailed) as error:
            new_employee(org, boss, name="Other", mobile=raw)
        assert error.value.details[0] == {"field": "mobile", "code": "duplicate", "message": error.value.message}
    assert Employee.objects.filter(mobile="01740000993").count() == 1


def test_a_duplicate_email_is_refused_ignoring_case(org, boss):
    new_employee(org, boss, email="Same@Example.com")
    with pytest.raises(ValidationFailed) as error:
        new_employee(org, boss, name="Other", email="SAME@example.COM")
    assert error.value.details[0]["field"] == "email"


def test_the_database_also_refuses_duplicates(org, boss):
    from django.db import IntegrityError, transaction

    first = new_employee(org, boss, mobile="01740000994", email="a@example.com")
    with pytest.raises(IntegrityError), transaction.atomic():
        Employee.objects.create(
            organization=org, name_bn="x", name_en="x", designation=first.designation, office=first.office,
            mobile="01740000994",
        )  # fmt: skip
    with pytest.raises(IntegrityError), transaction.atomic():
        Employee.objects.create(
            organization=org, name_bn="x", name_en="x", designation=first.designation, office=first.office,
            email="A@EXAMPLE.COM",
        )  # fmt: skip


def test_employee_validation(org, boss):
    with pytest.raises(ValidationFailed):
        new_employee(org, boss, mobile="12345")
    with pytest.raises(ValidationFailed):
        new_employee(org, boss, email="not-an-email")
    with pytest.raises(ValidationFailed):
        services_hrm.create_employee(
            name_bn="", name_en="x", designation=designation(org), office=office(org, "SSAE/WAY-LKM")
        )
    with pytest.raises(ValidationFailed):
        new_employee(org, boss, staff_type="BOSS")
    with pytest.raises(ValidationFailed):
        new_employee(org, boss, otp_channel_pref="fax")
    new_employee(org, boss, employee_no="E-1")
    with pytest.raises(ValidationFailed) as error:
        new_employee(org, boss, name="Other", employee_no="E-1")
    assert error.value.details[0]["field"] == "employee_no"
    inactive = designation(org, "WAYMAN")
    services_hrm.update_designation(inactive, is_active=False)
    with pytest.raises(ValidationFailed):
        new_employee(org, boss, designation=inactive)


def test_a_gang_must_belong_to_the_employees_office(org, boss):
    gang74 = Gang.objects.get(office__key="SSAE/WAY-CML", number="74")
    ok = new_employee(org, boss, key="SSAE/WAY-CML", gang=gang74)
    assert ok.gang_id == gang74.pk
    with pytest.raises(ValidationFailed) as error:
        new_employee(org, boss, key="SSAE/WAY-LKM", gang=gang74)
    assert error.value.details[0]["code"] == "wrong_office"


def test_an_inactive_office_takes_no_employees(org, boss):
    services.deactivate_office(office(org, "SSAE/WAY-LKM"))
    with pytest.raises(ConflictError):
        new_employee(org, boss, key="SSAE/WAY-LKM")


def test_update_employee_moves_offices_and_clears_the_gang(org, boss):
    gang = Gang.objects.get(office__key="SSAE/WAY-CML", number="75")
    e = new_employee(org, boss, key="SSAE/WAY-CML", gang=gang, mobile="01740000995")
    moved = services_hrm.update_employee(e, office=office(org, "SSAE/WAY-LKM"), name_en="Moved", actor=boss)
    assert (moved.office.key, moved.gang_id, moved.name_en) == ("SSAE/WAY-LKM", None, "Moved")
    back = services_hrm.update_employee(moved, office=office(org, "SSAE/WAY-CML"), gang=gang)
    assert back.gang_id == gang.pk
    changed = services_hrm.update_employee(back, mobile="01740000996", email="new@example.com", staff_type="KEYMAN")
    assert (changed.mobile, changed.email, changed.staff_type) == ("01740000996", "new@example.com", "KEYMAN")
    other = new_employee(org, boss, name="Other", mobile="01740000997")
    with pytest.raises(ValidationFailed):
        services_hrm.update_employee(other, mobile="01740000996")  # taken by the first one
    assert services_hrm.update_employee(other, mobile="01740000997").mobile == "01740000997"  # own number is fine
    with pytest.raises(ValidationFailed):
        services_hrm.update_employee(other, name_en="")
    with pytest.raises(ValidationFailed):
        services_hrm.update_employee(other, user=None)
    with pytest.raises(ValidationFailed):
        services_hrm.update_employee(other, staff_type="BOSS")


# ---- sections and gangs
def test_the_cumilla_sections_and_gangs_are_seeded(org):
    cml = office(org, "SSAE/WAY-CML")
    sections = {s.name_en: s for s in Section.objects.filter(office=cml)}
    assert set(sections) == {"Laksam – Cumilla", "Cumilla – Mainamati"}
    gangs = {g.number: g for g in Gang.objects.filter(office=cml)}
    assert sorted(gangs) == ["74", "75", "76", "77"]
    assert (gangs["74"].section.name_en, float(found(gangs["74"].km_from)), float(found(gangs["74"].km_to))) == (
        "Laksam – Cumilla",
        298.1,
        301.9,
    )
    assert gangs["76"].section.name_en == "Cumilla – Mainamati" and gangs["77"].wayman_count == 12
    assert (gangs["74"].mate_count, gangs["74"].keyman_count, gangs["74"].wayman_count) == (1, 1, 9)


def test_section_and_gang_rules(org, boss):
    lkm = office(org, "SSAE/WAY-LKM")
    section = services_hrm.create_section(
        office=lkm, name_bn="সেকশন", name_en="Test section", km_from="10", km_to="20.5", actor=boss
    )
    assert float(found(section.km_to)) == 20.5
    with pytest.raises(ValidationFailed):
        services_hrm.create_section(office=lkm, name_bn="x", name_en="Test section")  # duplicate name
    with pytest.raises(ValidationFailed):
        services_hrm.create_section(office=lkm, name_bn="x", name_en="Back", km_from="20", km_to="10")
    with pytest.raises(ValidationFailed):
        services_hrm.create_section(office=lkm, name_bn="x", name_en="Bad km", km_from="abc")
    with pytest.raises(ValidationFailed):
        services_hrm.create_section(office=office(org, "SUBDIV-CML"), name_bn="x", name_en="Not a store")
    gang = services_hrm.create_gang(section=section, number="৮১", km_from="10", km_to="12", mate_count=1, actor=boss)
    assert gang.number == "81" and gang.office_id == lkm.pk  # Bangla digits are stored as ASCII
    with pytest.raises(ValidationFailed) as error:
        services_hrm.create_gang(section=section, number="81")
    assert error.value.details[0]["code"] == "duplicate"
    with pytest.raises(ValidationFailed):
        services_hrm.create_gang(section=section, number="a b")
    with pytest.raises(ValidationFailed):
        services_hrm.create_gang(section=section, number="82", mate_count=-1)
    with pytest.raises(ValidationFailed):
        services_hrm.create_gang(section=section, number="82", km_from="9", km_to="5")
    # the same number may exist in another office
    other = services_hrm.create_section(office=office(org, "SSAE/WAY-DA"), name_bn="x", name_en="DA section")
    assert services_hrm.create_gang(section=other, number="81").number == "81"
    # update
    second = services_hrm.create_section(office=lkm, name_bn="x", name_en="Second")
    moved = services_hrm.update_gang(gang, section=second, wayman_count=7, is_active=True, actor=boss)
    assert (moved.section_id, moved.wayman_count) == (second.pk, 7)
    with pytest.raises(ValidationFailed):
        services_hrm.update_gang(gang, section=other)  # another office's section
    with pytest.raises(ValidationFailed):
        services_hrm.update_gang(gang, number="99")
    renamed = services_hrm.update_section(section, name_en="Renamed", km_to="30", actor=boss)
    assert (renamed.name_en, float(found(renamed.km_to))) == ("Renamed", 30.0)
    with pytest.raises(ValidationFailed):
        services_hrm.update_section(section, name_en="Second")
    with pytest.raises(ValidationFailed):
        services_hrm.update_section(section, office=lkm)
    services_hrm.update_section(second, is_active=False)
    with pytest.raises(ConflictError):
        services_hrm.create_gang(section=second, number="90")
    services_hrm.update_gang(gang, is_active=False)
    with pytest.raises(ConflictError):
        new_employee(org, boss, key="SSAE/WAY-LKM", gang=gang)


# ---- logins
def test_a_login_creates_the_user_assigns_roles_and_sends_the_link(org, boss, recorder):
    e = new_employee(org, boss, name="Login Person", email="login.person@example.com")
    profiles = list(
        BrRoleProfile.objects.filter(role__code__in=["SSAE-LKM", "SK-LKM"]).select_related("role", "office")
    )
    result = services_hrm.create_login(e, profiles, actor=boss)
    e.refresh_from_db()
    user = result.user
    assert e.user_id == user.pk and user.username == "login.person" and result.link_sent
    assert {a.role.code for a in RoleAssignment.objects.filter(user=user, is_active=True)} == {"SSAE-LKM", "SK-LKM"}
    assert {o.key for o in services_stores(user, org)} == {"SSAE/WAY-LKM"}
    [(who, link)] = recorder.sent
    assert (who, link) == (user.username, "/login/first") and user.email == "login.person@example.com"
    assert not LoginAccount.objects.filter(user=user).exists()  # no password until the person chooses one


def services_stores(user, org):
    from apps.br_org import selectors

    return selectors.user_offices(user, org)


def test_a_person_with_only_a_mobile_signs_in_with_it(org, boss, recorder):
    e = new_employee(org, boss, name="Mobile Only", mobile="01740000998")
    profile = BrRoleProfile.objects.filter(role__code="REQ-LKM").select_related("role", "office").get()
    result = services_hrm.create_login(e, [profile], actor=boss)
    assert result.user.username == "01740000998" and result.user.email == "01740000998@mobile.invalid"
    assert services_hrm.username_for(e) == "01740000998"


def test_a_login_needs_a_contact_roles_and_an_active_unlinked_employee(org, boss, recorder, settings):
    settings.BR_DEMO_MODE = False
    profile = BrRoleProfile.objects.filter(role__code="SK-LKM").select_related("role", "office").get()
    nobody = new_employee(org, boss, name="No Contact", mobile="")
    with pytest.raises(ValidationFailed) as error:
        services_hrm.create_login(nobody, [profile], actor=boss)
    assert error.value.details[0] | {"message": ""} == {"field": "mobile", "code": "required", "message": ""}
    e = new_employee(org, boss, name="Has Mail", email="has.mail@example.com")
    with pytest.raises(ValidationFailed):
        services_hrm.create_login(e, [], actor=boss)
    services_hrm.create_login(e, [profile], actor=boss)
    with pytest.raises(ConflictError) as again:
        services_hrm.create_login(e, [profile], actor=boss)
    assert again.value.code == "has_login"
    gone = new_employee(org, boss, name="Gone", email="gone@example.com")
    services_hrm.set_employee_active(gone, False)
    with pytest.raises(ConflictError):
        services_hrm.create_login(gone, [profile], actor=boss)
    clash = new_employee(org, boss, name="Clash", mobile="01740000999")
    person("01740000999")  # a user with that sign-in name exists already
    with pytest.raises(ValidationFailed) as dup:
        services_hrm.create_login(clash, [profile], actor=boss)
    assert dup.value.details[0]["code"] == "duplicate"
    with pytest.raises(ValidationFailed):
        services_hrm.create_login(clash, [profile], actor=boss, username="chosen")  # only in demo mode
    with pytest.raises(ValidationFailed):
        services_hrm.create_login(clash, [profile], actor=boss, demo_password="x")  # demo mode is off


def test_a_person_with_a_login_keeps_a_number(org, boss, recorder):
    profile = BrRoleProfile.objects.filter(role__code="SK-LKM").select_related("role", "office").get()
    mail_only = new_employee(org, boss, name="Mail Only", mobile="", email="mail.only@example.com")
    with pytest.raises(ValidationFailed) as error:
        services_hrm.create_login(mail_only, [profile], actor=boss)
    assert error.value.details[0]["field"] == "mobile" and recorder.sent == []
    e = new_employee(org, boss, name="Has Login", mobile="01740000801", email="has.login@example.com")
    services_hrm.create_login(e, [profile], actor=boss)
    with pytest.raises(ValidationFailed) as error:
        services_hrm.update_employee(e, mobile="")
    assert error.value.details[0]["code"] == "required"
    assert services_hrm.update_employee(e, mobile="01740000802").mobile == "01740000802"


def test_the_number_another_person_signs_in_with_is_refused(org, boss):
    """CO-243: the first Admin has no staff record; the number lives in the login account."""
    services_password.store(boss, "a-long-password-1")
    LoginAccount.objects.filter(user=boss).update(mobile="01740000803")
    with pytest.raises(ValidationFailed) as error:
        new_employee(org, boss, name="Same Number", mobile="+88 01740-000803")
    assert error.value.details[0]["field"] == "mobile"
    e = new_employee(org, boss, name="Other Number", mobile="01740000804")
    with pytest.raises(ValidationFailed):
        services_hrm.update_employee(e, mobile="01740000803")


def test_the_demo_password_is_for_the_demo_only(org, boss, settings):
    settings.BR_DEMO_MODE = False
    with pytest.raises(ValidationFailed):
        services_hrm.set_demo_password(boss, "Demo@BR-12345")
    assert not LoginAccount.objects.filter(user=boss).exists()


def test_a_role_of_another_organization_is_refused(org, boss, recorder):
    from core.organizations.models import Organization
    from core.rbac import services as rbac_services

    other = Organization.objects.create(code="OTHER", name_en="Other")
    foreign = rbac_services.create_role(None, other, {"code": "F", "name_en": "f", "permissions": []})
    e = new_employee(org, boss, name="Mail", email="mail.foreign@example.com")
    with pytest.raises(ValidationFailed):
        services_hrm.create_login(e, [], extra_roles=[foreign], actor=boss)


def test_a_failure_halfway_leaves_nothing_behind(org, boss, recorder, monkeypatch):
    e = new_employee(org, boss, name="Half Done", email="half.done@example.com")
    profile = BrRoleProfile.objects.filter(role__code="SK-LKM").select_related("role", "office").get()

    def boom(*args, **kwargs):
        raise RuntimeError("assignment failed")

    monkeypatch.setattr("core.rbac.services.assign_role", boom)
    with pytest.raises(RuntimeError):
        services_hrm.create_login(e, [profile], actor=boss)
    e.refresh_from_db()
    assert e.user_id is None and not User.objects.filter(username="half.done").exists()


def test_a_failed_link_keeps_the_account_and_says_so(org, boss, settings, caplog):
    settings.BR_LOGIN_NOTIFIER = "apps.br_org.tests.conftest.Failing"
    e = new_employee(org, boss, name="No Link", email="no.link@example.com")
    profile = BrRoleProfile.objects.filter(role__code="SK-LKM").select_related("role", "office").get()
    with caplog.at_level(logging.WARNING):
        result = services_hrm.create_login(e, [profile], actor=boss)
    assert result.link_sent is False and User.objects.filter(username="no.link").exists()
    assert "login message not sent" in caplog.text


def test_the_stand_in_notifier_logs_the_link(org, boss, caplog, settings):
    settings.BR_LOGIN_NOTIFIER = "apps.br_org.notifiers.LoggingLoginNotifier"  # 2.2 made the OTP one default
    e = new_employee(org, boss, name="Logged", email="logged@example.com")
    profile = BrRoleProfile.objects.filter(role__code="SK-LKM").select_related("role", "office").get()
    with caplog.at_level(logging.INFO, logger="apps.br_org.notifiers"):
        services_hrm.create_login(e, [profile], actor=boss)
    assert "login page for logged: /login/first" in caplog.text


def test_reset_and_deactivate_a_login(org, boss, recorder):
    e = new_employee(org, boss, name="Resettable", email="reset.me@example.com")
    profile = BrRoleProfile.objects.filter(role__code="SK-LKM").select_related("role", "office").get()
    user = services_hrm.create_login(e, [profile], actor=boss).user
    recorder.sent.clear()
    assert services_hrm.reset_login(user, actor=boss) is True
    assert recorder.sent == [(user.username, "/login/forgot")]
    closed = services_hrm.deactivate_login(e, actor=boss)
    assert closed.is_active is False
    with pytest.raises(ConflictError):
        services_hrm.reset_login(user, actor=boss)
    stranger = person("not-an-employee")
    with pytest.raises(ConflictError):
        services_hrm.reset_login(stranger, actor=boss)
    with pytest.raises(ConflictError):
        services_hrm.deactivate_login(new_employee(org, boss, name="No login"), actor=boss)


def test_making_an_employee_inactive_closes_the_login(org, boss, recorder):
    e = new_employee(org, boss, name="Leaver", email="leaver@example.com")
    profile = BrRoleProfile.objects.filter(role__code="SK-LKM").select_related("role", "office").get()
    user = services_hrm.create_login(e, [profile], actor=boss).user
    services_hrm.set_employee_active(e, False, actor=boss)
    user.refresh_from_db()
    assert user.is_active is False and e.is_active is False
    assert services_hrm.set_employee_active(e, False).is_active is False  # twice is fine
    assert services_hrm.set_employee_active(e, True).is_active is True


# ---- CSV import
HEADER = "employee_no,name_bn,name_en,designation,office,gang,staff_type,mobile,email\n"


def test_the_import_creates_all_rows(org):
    text = HEADER + (
        "N1,আলী,Ali,MATE,SSAE/WAY-CML,74,,01750000001,ali@example.com\n"
        "N2,বেলাল,Belal,keyman,SSAE/WAY-CML,৭৫,KEYMAN,+8801750000002,\n"
        ",কামাল,Kamal,WAYMAN,SSAE/WAY-LKM,,,,\n"
    )
    report = services_hrm.import_employees(text)
    assert report.ok and report.created == 3
    belal = Employee.objects.get(employee_no="N2")
    assert (found(belal.gang).number, belal.mobile, belal.designation.code) == ("75", "01750000002", "KEYMAN")


def test_a_bad_row_saves_nothing_and_every_error_is_listed(org):
    before = Employee.objects.count()
    text = HEADER + (
        "N1,আলী,Ali,MATE,SSAE/WAY-CML,74,,01750000001,\n"  # fine
        "N2,বেলাল,Belal,MATE,SSAE/WAY-CML,74,,01750000001,\n"  # same mobile as line 2
        "N3,কামাল,Kamal,NOSUCH,SSAE/WAY-CML,,,,\n"
        "N4,জামাল,Jamal,MATE,NO-OFFICE,,,,\n"
        "N5,সামাদ,Samad,MATE,SSAE/WAY-CML,99,,,\n"
        "N6,,Nobody,MATE,SSAE/WAY-CML,,,,\n"
    )
    report = services_hrm.import_employees(text)
    assert not report.ok and report.created == 0
    assert [(e.line, e.field) for e in report.errors] == [
        (3, "mobile"),
        (4, "designation"),
        (5, "office"),
        (6, "gang"),
        (7, "name_en"),
    ] or [e.line for e in report.errors] == [3, 4, 5, 6, 7]
    assert Employee.objects.count() == before  # nothing was written, not even the good first row


def test_the_import_checks_the_file_as_a_whole(org):
    with pytest.raises(services_hrm.ImportFileError):
        services_hrm.import_employees("")
    with pytest.raises(services_hrm.ImportFileError, match="Missing column"):
        services_hrm.import_employees("name_en,office\nA,B\n")
    with pytest.raises(services_hrm.ImportFileError, match="Unknown column"):
        services_hrm.import_employees(HEADER.strip() + ",shoe_size\n")
    assert services_hrm.import_employees("\ufeff" + HEADER).created == 0  # a BOM and no rows


def test_the_import_can_be_limited_to_some_offices(org):
    cml_only = Office.objects.filter(key="SSAE/WAY-CML")
    text = HEADER + ",আলী,Ali,MATE,SSAE/WAY-LKM,,,,\n"
    report = services_hrm.import_employees(text, office_scope=cml_only)
    assert not report.ok and report.errors[0].field == "office"


def test_the_import_command(org, tmp_path):
    good = tmp_path / "good.csv"
    good.write_text(HEADER + ",আলী,Ali,MATE,SSAE/WAY-CML,74,,01750000010,\n", encoding="utf-8")
    out = __import__("io").StringIO()
    call_command("import_employees", "--file", str(good), "--dry-run", stdout=out)
    assert "1 would be created" in out.getvalue() and not Employee.objects.filter(mobile="01750000010").exists()
    call_command("import_employees", "--file", str(good), stdout=out)
    assert Employee.objects.filter(mobile="01750000010").exists()
    bad = tmp_path / "bad.csv"
    bad.write_text(HEADER + ",আলী,Ali,MATE,SSAE/WAY-CML,74,,01750000010,\n", encoding="utf-8")  # the mobile now exists
    err = __import__("io").StringIO()
    with pytest.raises(CommandError, match="Nothing was saved"):
        call_command("import_employees", "--file", str(bad), stdout=out, stderr=err)
    assert "line 2: mobile:" in err.getvalue()
    with pytest.raises(CommandError, match="Cannot read"):
        call_command("import_employees", "--file", str(tmp_path / "nope.csv"))
    nohead = tmp_path / "nohead.csv"
    nohead.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(CommandError, match="Missing column"):
        call_command("import_employees", "--file", str(nohead))


# ---- the demo seed
DEMO = {
    "br.admin": ("BR-ADMIN",), "adg.infra": ("ADG-INFRA-HQ",), "ce.east": ("CE-E",), "den1.ctg": ("DEN1-CTG",),
    "aen.cml": ("AEN-CML",), "saen.cml": ("SAEN-CML",), "ssae.cml": ("SSAE-CML",), "sk.cml": ("SK-CML",),
    "ssae.lkm": ("SSAE-LKM",), "sk.lkm": ("SK-LKM",), "01730000228": ("REQ-CML",),
}  # fmt: skip


def test_the_demo_users_of_the_manual_exist_with_their_roles(org):
    for username, roles in DEMO.items():
        user = User.objects.get(username=username)
        assert {a.role.code for a in RoleAssignment.objects.filter(user=user, is_active=True)} == set(roles), username
        assert Employee.objects.get(user=user).office is not None
    assert not hasattr(Employee, "password")


def test_the_demo_users_see_what_the_manual_says(org):
    from apps.br_org import selectors

    def stores(username):
        return {
            o.key.removeprefix("SSAE/WAY-") for o in selectors.user_offices(User.objects.get(username=username), org)
        }

    assert stores("aen.cml") == {"CML", "LKM"} == stores("saen.cml")
    assert stores("ssae.cml") == stores("sk.cml") == {"CML"}
    assert stores("ssae.lkm") == stores("sk.lkm") == {"LKM"}
    assert len(stores("den1.ctg")) == 6 and len(stores("adg.infra")) == 49 == len(stores("br.admin"))
    assert stores("ce.east") and stores("01730000228") == {"CML"}
    assert selectors.user_dashboard_type(User.objects.get(username="br.admin"), org) == "ADMIN"
    assert selectors.user_dashboard_type(User.objects.get(username="sk.cml"), org) == "KEEPER"
    requester = Employee.objects.get(user__username="01730000228")
    assert (requester.designation.code, found(requester.gang).number, requester.mobile) == (
        "MATE",
        "74",
        "01730000228",
    )


def test_the_demo_admin_holds_every_permission(org):
    from core.rbac import registry

    admin = User.objects.get(username="br.admin")
    for code in registry.codes():
        assert rbac_selectors.has_permission(admin, org, code), code


def test_the_demo_users_seed_is_idempotent_and_needs_a_password(org, monkeypatch, settings):
    settings.BR_DEMO_MODE = True
    out = __import__("io").StringIO()
    call_command("seed_br_demo", "--only", "demo_users", stdout=out)
    assert "seed demo_users: created 0" in out.getvalue()
    monkeypatch.delenv("SEED_DEMO_PASSWORD")
    settings.DEBUG = False
    with pytest.raises(CommandError, match="SEED_DEMO_PASSWORD"):
        call_command("seed_br_demo", "--only", "demo_users")
    settings.DEBUG = True
    call_command("seed_br_demo", "--only", "demo_users", stdout=out)  # the published demo password in development


def test_the_demo_seed_needs_a_super_admin(org, settings):
    settings.BR_DEMO_MODE = True
    User.objects.filter(is_super_admin=True).update(is_active=False)
    Employee.objects.filter(user__username="sk.lkm").update(user=None)
    with pytest.raises(ConflictError) as error:
        call_command("seed_br_demo", "--only", "demo_users", stdout=__import__("io").StringIO())
    assert error.value.code == "no_actor"


def test_choosing_english_is_saved_and_reaches_the_messages(org, boss):
    """Audit 10.2: with no saved choice core said "en", so choosing English was no change and messages stayed Bangla."""
    from apps.br_comms.otp import language_of
    from core.accounts import selectors as account_selectors
    from core.accounts import services as account_services

    employee = new_employee(org, boss, name="English Reader", email="english.reader@example.com")
    user = User.objects.create(username="lang", external_id="kc-lang", is_active=True)
    employee.user = user
    employee.save()
    user = User.objects.get(pk=user.pk)
    assert account_selectors.get_preferences(user).language == "bn"  # the screen and the messages agree
    account_services.update_preferences(user, {"language": "en"})
    employee.save()  # a later change of the person keeps the choice
    assert language_of(User.objects.get(pk=user.pk)) == "en"
