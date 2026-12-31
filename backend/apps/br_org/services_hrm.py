# ruff: noqa: RUF001  # Bangla digits in the messages look like Latin letters to the linter
"""Mini HRM (1.4): designations, employees, sections, gangs, logins and the CSV import. Business rules live here;
views stay thin. A person chooses the password at the first login (`apps.br_login`);
only the demo seed sets one directly."""

from __future__ import annotations

import csv
import io
import logging
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from django.conf import settings
from django.db import transaction

from core.accounts import services as accounts_services
from core.accounts.models import User
from core.audit import services as audit
from core.common.digits import bangla_digits
from core.common.exceptions import ConflictError, ValidationFailed
from core.organizations import services as org_services
from core.organizations.models import OrganizationMembership
from core.rbac import services as rbac_services
from core.rbac.models import Role, RoleAssignment

from . import notifiers
from .models import (
    BrRoleProfile,
    Designation,
    Employee,
    Gang,
    Office,
    OfficeStatus,
    OtpChannelPref,
    Section,
    StaffType,
)
from .phone import normalise_mobile
from .services import _invalid, br_organization

logger = logging.getLogger(__name__)

_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9/ ._-]{0,19}$")
GANG_NO_RE = re.compile(r"^[0-9A-Za-z]{1,8}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _text(value: object) -> str:
    return str(value or "").strip()


def _km(field_name: str, value: object) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        raise _invalid(field_name, "Enter a number of kilometres.", "কিলোমিটার সংখ্যায় লিখুন।") from None
    if number < 0 or number >= Decimal("100000"):
        raise _invalid(
            field_name, "Kilometres are between 0 and 99999.999.", "কিলোমিটার ০ থেকে ৯৯৯৯৯.৯৯৯ এর মধ্যে হবে।"
        )
    return number.quantize(Decimal("0.001"))


def _km_range(km_from: Decimal | None, km_to: Decimal | None) -> None:
    if km_from is not None and km_to is not None and km_to < km_from:
        raise _invalid("km_to", "The end is before the start.", "শেষ কিমি শুরুর আগে।", "range")


# ---------------------------------------------------------------- designations
@transaction.atomic
def create_designation(
    *,
    code: str,
    name_bn: str,
    name_en: str,
    staff_type: str = StaffType.OTHER,
    sort: int = 0,
    actor: User | None = None,
    organization: Any = None,
) -> Designation:
    organization = organization or br_organization()
    code = _text(code).upper()
    if not CODE_RE.match(code):
        raise _invalid("code", "The code uses capital letters, digits and `/ . _ -` (up to 20).", "কোড ভুল।")
    if not _text(name_en) or not _text(name_bn):
        raise _invalid("name_en", "Enter the name in Bangla and English.", "বাংলা ও ইংরেজি নাম দিন।", "required")
    if staff_type not in StaffType.values:
        raise _invalid("staff_type", "Unknown staff type.", "অজানা কর্মীর ধরন।")
    if Designation.objects.for_org(organization).filter(code=code).exists():
        raise _invalid("code", "This code is already used.", "এই কোডটি ইতিমধ্যে ব্যবহৃত।", "duplicate")
    row = Designation.objects.create(
        organization=organization, code=code, name_bn=_text(name_bn), name_en=_text(name_en),
        staff_type=staff_type, sort=sort, created_by=actor, updated_by=actor,
    )  # fmt: skip
    audit.record(actor, "br_org.designation.created", row, {}, organization=organization)
    return row


@transaction.atomic
def update_designation(designation: Designation, *, actor: User | None = None, **changes: Any) -> Designation:
    unknown = set(changes) - {"name_bn", "name_en", "staff_type", "sort", "is_active"}
    if unknown:
        raise _invalid("fields", "The code cannot be changed.", "কোড পরিবর্তনযোগ্য নয়।", "read_only")
    if "staff_type" in changes and changes["staff_type"] not in StaffType.values:
        raise _invalid("staff_type", "Unknown staff type.", "অজানা কর্মীর ধরন।")
    for name, value in changes.items():
        setattr(designation, name, _text(value) if name.startswith("name_") else value)
    if not designation.name_en or not designation.name_bn:
        raise _invalid("name_en", "Enter the name in Bangla and English.", "বাংলা ও ইংরেজি নাম দিন।", "required")
    designation.updated_by = actor
    designation.save()
    audit.record(actor, "br_org.designation.updated", designation, {}, organization=designation.organization)
    return designation


# ---------------------------------------------------------------- sections and gangs
def _check_store_office(office: Office) -> None:
    if not office.level.is_store:
        raise _invalid(
            "office", "Sections and gangs belong to an SSAE/WAY office.", "শাখা ও গ্যাং SSAE/WAY অফিসের।", "wrong_level"
        )
    if office.status == OfficeStatus.CLOSED:
        raise ConflictError("The office is inactive.", message_bn="অফিসটি নিষ্ক্রিয়।", code="inactive")


@transaction.atomic
def create_section(
    *,
    office: Office,
    name_bn: str,
    name_en: str,
    km_from: object = None,
    km_to: object = None,
    actor: User | None = None,
) -> Section:
    _check_store_office(office)
    if not _text(name_en) or not _text(name_bn):
        raise _invalid("name_en", "Enter the name in Bangla and English.", "বাংলা ও ইংরেজি নাম দিন।", "required")
    start, end = _km("km_from", km_from), _km("km_to", km_to)
    _km_range(start, end)
    if Section.objects.filter(office=office, name_en=_text(name_en)).exists():
        raise _invalid("name_en", "This office already has a section with this name.", "এই নামে শাখা আছে।", "duplicate")
    section = Section.objects.create(
        organization=office.organization, office=office, name_bn=_text(name_bn), name_en=_text(name_en),
        km_from=start, km_to=end, created_by=actor, updated_by=actor,
    )  # fmt: skip
    audit.record(
        actor, "br_org.section.created", section, {}, organization=office.organization, org_unit_id=office.org_unit_id
    )
    return section


def link_section_to_line(section: Section, line: Any) -> None:
    """The map import says which rail line a section lies on (a system step, so no audit row)."""
    section.line = line
    section.save(update_fields=["line", "updated_at"])


@transaction.atomic
def update_section(section: Section, *, actor: User | None = None, **changes: Any) -> Section:
    unknown = set(changes) - {"name_bn", "name_en", "km_from", "km_to", "is_active"}
    if unknown:
        raise _invalid("fields", "The office cannot be changed.", "অফিস পরিবর্তনযোগ্য নয়।", "read_only")
    for name in ("name_bn", "name_en"):
        if name in changes:
            setattr(section, name, _text(changes[name]))
    for name in ("km_from", "km_to"):
        if name in changes:
            setattr(section, name, _km(name, changes[name]))
    if "is_active" in changes:
        section.is_active = bool(changes["is_active"])
    if not section.name_en or not section.name_bn:
        raise _invalid("name_en", "Enter the name in Bangla and English.", "বাংলা ও ইংরেজি নাম দিন।", "required")
    _km_range(section.km_from, section.km_to)
    if Section.objects.filter(office=section.office, name_en=section.name_en).exclude(pk=section.pk).exists():
        raise _invalid("name_en", "This office already has a section with this name.", "এই নামে শাখা আছে।", "duplicate")
    section.updated_by = actor
    section.save()
    audit.record(
        actor, "br_org.section.updated", section, {},
        organization=section.organization, org_unit_id=section.office.org_unit_id,
    )  # fmt: skip
    return section


def _gang_number(raw: object) -> str:
    number = _text(raw).translate(_BANGLA_DIGITS)
    if not GANG_NO_RE.match(number):
        raise _invalid("number", "The gang number is letters and digits (up to 8).", "গ্যাং নম্বর ভুল।")
    return number


def _count(field_name: str, value: object) -> int:
    try:
        number = int(str(value))
    except ValueError:
        raise _invalid(field_name, "Enter a whole number.", "পূর্ণ সংখ্যা দিন।") from None
    if not 0 <= number <= 500:
        raise _invalid(field_name, "Enter a number from 0 to 500.", "০ থেকে ৫০০ এর মধ্যে দিন।")
    return number


@transaction.atomic
def create_gang(
    *,
    section: Section,
    number: object,
    km_from: object = None,
    km_to: object = None,
    mate_count: object = 0,
    keyman_count: object = 0,
    wayman_count: object = 0,
    actor: User | None = None,
) -> Gang:
    if not section.is_active:
        raise ConflictError("The section is inactive.", message_bn="শাখাটি নিষ্ক্রিয়।", code="inactive")
    number = _gang_number(number)
    start, end = _km("km_from", km_from), _km("km_to", km_to)
    _km_range(start, end)
    if Gang.objects.filter(office=section.office, number=number).exists():
        raise _invalid(
            "number",
            f"Gang {number} already exists in this office.",
            f"গ্যাং {bangla_digits(number)} আছে।",
            "duplicate",
        )
    gang = Gang.objects.create(
        organization=section.organization, section=section, office=section.office, number=number,
        km_from=start, km_to=end, mate_count=_count("mate_count", mate_count),
        keyman_count=_count("keyman_count", keyman_count), wayman_count=_count("wayman_count", wayman_count),
        created_by=actor, updated_by=actor,
    )  # fmt: skip
    audit.record(
        actor, "br_org.gang.created", gang, {},
        organization=section.organization, org_unit_id=section.office.org_unit_id,
    )  # fmt: skip
    return gang


@transaction.atomic
def update_gang(gang: Gang, *, actor: User | None = None, **changes: Any) -> Gang:
    """Km range, the seeded headcounts, the active flag, or a move to another section of the same office."""
    unknown = set(changes) - {"section", "km_from", "km_to", "mate_count", "keyman_count", "wayman_count", "is_active"}
    if unknown:
        raise _invalid(
            "fields", "The number and the office cannot be changed.", "নম্বর ও অফিস পরিবর্তনযোগ্য নয়।", "read_only"
        )
    if "section" in changes:
        section = changes["section"]
        if section.office_id != gang.office_id:
            raise _invalid("section", "The section belongs to another office.", "শাখাটি অন্য অফিসের।", "wrong_office")
        gang.section = section
    for name in ("km_from", "km_to"):
        if name in changes:
            setattr(gang, name, _km(name, changes[name]))
    for name in ("mate_count", "keyman_count", "wayman_count"):
        if name in changes:
            setattr(gang, name, _count(name, changes[name]))
    if "is_active" in changes:
        gang.is_active = bool(changes["is_active"])
    _km_range(gang.km_from, gang.km_to)
    gang.updated_by = actor
    gang.save()
    audit.record(
        actor, "br_org.gang.updated", gang, {}, organization=gang.organization, org_unit_id=gang.office.org_unit_id
    )
    return gang


# ---------------------------------------------------------------- employees
def _number_taken(mobile: str, employee: Employee | None) -> bool:
    """Does somebody without a staff record (the first Admin) sign in with this number? (CO-243)"""
    from apps.br_login.models import LoginAccount  # br_login builds on this app

    accounts = LoginAccount.objects.filter(mobile=mobile)
    if employee is not None and employee.user_id is not None:
        accounts = accounts.exclude(user_id=employee.user_id)
    return accounts.exists()


def _clean_contact(
    organization: Any, mobile: object, email: object, exclude: Employee | None
) -> tuple[str | None, str | None]:
    """Normalise and check the mobile (`01XXXXXXXXX`, unique) and the e-mail (lower-case, unique ignoring case)."""
    clean_mobile: str | None = None
    if _text(mobile):
        clean_mobile = normalise_mobile(_text(mobile))
        if clean_mobile is None:
            raise _invalid(
                "mobile", "Enter a Bangladesh mobile number like 01XXXXXXXXX.", "০১XXXXXXXXX ধরনের মোবাইল নম্বর দিন।"
            )
    clean_email: str | None = None
    if _text(email):
        clean_email = _text(email).lower()
        if not EMAIL_RE.match(clean_email):
            raise _invalid("email", "Enter a valid e-mail address.", "সঠিক ইমেইল ঠিকানা দিন।")
    others = Employee.objects.for_org(organization)
    if exclude is not None:
        others = others.exclude(pk=exclude.pk)
    if clean_mobile and (others.filter(mobile=clean_mobile).exists() or _number_taken(clean_mobile, exclude)):
        raise _invalid(
            "mobile", "This mobile number belongs to another employee.", "মোবাইল নম্বরটি অন্য কর্মীর।", "duplicate"
        )
    if clean_email and others.filter(email__iexact=clean_email).exists():
        raise _invalid("email", "This e-mail belongs to another employee.", "ইমেইলটি অন্য কর্মীর।", "duplicate")
    return clean_mobile, clean_email


def _check_gang(office: Office, gang: Gang | None) -> None:
    if gang is None:
        return
    if gang.office_id != office.pk:
        raise _invalid("gang", "The gang belongs to another office.", "গ্যাংটি অন্য অফিসের।", "wrong_office")
    if not gang.is_active:
        raise ConflictError("The gang is inactive.", message_bn="গ্যাংটি নিষ্ক্রিয়।", code="inactive")


def _default_channel(mobile: str | None, email: str | None) -> str:
    if email:
        return OtpChannelPref.EMAIL
    return OtpChannelPref.SMS if mobile else OtpChannelPref.NONE


def _employee_state(employee: Employee) -> dict[str, object]:
    return audit.snapshot(
        employee,
        ("employee_no", "name_en", "designation", "office", "gang", "staff_type", "mobile", "email", "is_active"),
    )


@transaction.atomic
def create_employee(
    *,
    name_bn: str,
    name_en: str,
    designation: Designation,
    office: Office,
    gang: Gang | None = None,
    staff_type: str | None = None,
    employee_no: str | None = None,
    mobile: object = None,
    email: object = None,
    otp_channel_pref: str | None = None,
    actor: User | None = None,
) -> Employee:
    organization = office.organization
    if not _text(name_en) or not _text(name_bn):
        raise _invalid("name_en", "Enter the name in Bangla and English.", "বাংলা ও ইংরেজি নাম দিন।", "required")
    if not designation.is_active or designation.organization_id != organization.pk:
        raise _invalid("designation", "Designation not found.", "পদবি পাওয়া যায়নি।", "not_found")
    if office.status == OfficeStatus.CLOSED:
        raise ConflictError("The office is inactive.", message_bn="অফিসটি নিষ্ক্রিয়।", code="inactive")
    _check_gang(office, gang)
    staff_type = staff_type or designation.staff_type
    if staff_type not in StaffType.values:
        raise _invalid("staff_type", "Unknown staff type.", "অজানা কর্মীর ধরন।")
    number = _text(employee_no) or None
    if number and Employee.objects.for_org(organization).filter(employee_no=number).exists():
        raise _invalid("employee_no", "This employee number is already used.", "কর্মী নম্বরটি ব্যবহৃত।", "duplicate")
    clean_mobile, clean_email = _clean_contact(organization, mobile, email, None)
    channel = otp_channel_pref or _default_channel(clean_mobile, clean_email)
    if channel not in OtpChannelPref.values:
        raise _invalid("otp_channel_pref", "Unknown channel.", "অজানা মাধ্যম।")
    employee = Employee.objects.create(
        organization=organization, employee_no=number, name_bn=_text(name_bn), name_en=_text(name_en),
        designation=designation, office=office, gang=gang, staff_type=staff_type, mobile=clean_mobile,
        email=clean_email, otp_channel_pref=channel, created_by=actor, updated_by=actor,
    )  # fmt: skip
    audit.record(
        actor, "br_org.employee.created", employee, audit.diff({}, _employee_state(employee)),
        organization=organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
    return employee


EMPLOYEE_EDITABLE = {
    "name_bn", "name_en", "designation", "office", "gang", "staff_type", "employee_no", "mobile", "email",
    "otp_channel_pref",
}  # fmt: skip


@transaction.atomic
def update_employee(employee: Employee, *, actor: User | None = None, **changes: Any) -> Employee:
    """Change details, move the person to another office (the gang is cleared unless a gang of the new office is
    given) or to another gang. The login, if any, is not touched."""
    unknown = set(changes) - EMPLOYEE_EDITABLE
    if unknown:
        raise _invalid("fields", f"Cannot change: {', '.join(sorted(unknown))}.", "পরিবর্তনযোগ্য নয়।", "read_only")
    organization = employee.organization
    before = _employee_state(employee)
    if "office" in changes:
        office = changes["office"]
        if office.status == OfficeStatus.CLOSED:
            raise ConflictError("The office is inactive.", message_bn="অফিসটি নিষ্ক্রিয়।", code="inactive")
        if office.pk != employee.office_id and "gang" not in changes:
            employee.gang = None
        employee.office = office
    if "gang" in changes:
        employee.gang = changes["gang"]
    _check_gang(employee.office, employee.gang)
    if "designation" in changes:
        designation = changes["designation"]
        if not designation.is_active or designation.organization_id != organization.pk:
            raise _invalid("designation", "Designation not found.", "পদবি পাওয়া যায়নি।", "not_found")
        employee.designation = designation
    for name in ("name_bn", "name_en"):
        if name in changes:
            setattr(employee, name, _text(changes[name]))
    if not employee.name_en or not employee.name_bn:
        raise _invalid("name_en", "Enter the name in Bangla and English.", "বাংলা ও ইংরেজি নাম দিন।", "required")
    if "staff_type" in changes:
        if changes["staff_type"] not in StaffType.values:
            raise _invalid("staff_type", "Unknown staff type.", "অজানা কর্মীর ধরন।")
        employee.staff_type = changes["staff_type"]
    if "employee_no" in changes:
        number = _text(changes["employee_no"]) or None
        if (
            number
            and Employee.objects.for_org(organization).filter(employee_no=number).exclude(pk=employee.pk).exists()
        ):
            raise _invalid(
                "employee_no", "This employee number is already used.", "কর্মী নম্বরটি ব্যবহৃত।", "duplicate"
            )
        employee.employee_no = number
    if {"mobile", "email"} & changes.keys():
        employee.mobile, employee.email = _clean_contact(
            organization,
            changes.get("mobile", employee.mobile),
            changes.get("email", employee.email),
            employee,
        )
        if employee.user_id is not None:
            _login_number_required(employee)
    if "otp_channel_pref" in changes:
        if changes["otp_channel_pref"] not in OtpChannelPref.values:
            raise _invalid("otp_channel_pref", "Unknown channel.", "অজানা মাধ্যম।")
        employee.otp_channel_pref = changes["otp_channel_pref"]
    employee.updated_by = actor
    employee.save()
    audit.record(
        actor, "br_org.employee.updated", employee, audit.diff(before, _employee_state(employee)),
        organization=organization, org_unit_id=employee.office.org_unit_id,
    )  # fmt: skip
    return employee


@transaction.atomic
def set_employee_active(employee: Employee, active: bool, *, actor: User | None = None) -> Employee:
    """Employees are never deleted. Making one inactive also closes their login."""
    if employee.is_active == active:
        return employee
    before = _employee_state(employee)
    if not active and employee.user is not None and employee.user.is_active:
        deactivate_login(employee, actor=actor)
    employee.is_active = active
    employee.updated_by = actor
    employee.save()
    audit.record(
        actor, "br_org.employee.deactivated" if not active else "br_org.employee.reactivated", employee,
        audit.diff(before, _employee_state(employee)),
        organization=employee.organization, org_unit_id=employee.office.org_unit_id,
    )  # fmt: skip
    return employee


# ---------------------------------------------------------------- logins
@dataclass
class LoginResult:
    user: User
    link_sent: bool  # False when no link went out (demo password, or the notifier failed)


def system_actor() -> User:
    """Who a seed or command acts as: the first active super admin (core's `make seed` makes one)."""
    actor = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
    if actor is None:
        raise ConflictError(
            "No super admin exists to act as. Run `make seed` first.",
            message_bn="কোনো সুপার অ্যাডমিন নেই। আগে `make seed` চালান।",
            code="no_actor",
        )
    return actor


def username_for(employee: Employee) -> str:
    """The sign-in name: the e-mail before the `@` (core names have no `@`), else the mobile in local form."""
    if employee.email:
        return re.sub(r"[^a-z0-9._-]", "", employee.email.lower().split("@", 1)[0])
    if employee.mobile:
        return employee.mobile
    raise _invalid(
        "employee",
        "The employee needs an e-mail or a mobile number to get a login.",
        "লগইনের জন্য ইমেইল বা মোবাইল লাগবে।",
        "contact_required",
    )


def _user_email(employee: Employee, username: str) -> str:
    """Core wants an e-mail on every user. A person with only a mobile gets a reserved-domain address that can never
    receive mail (`.invalid`); they are reached by SMS (D-BR-018)."""
    return employee.email or f"{username}@mobile.invalid"


def _login_number_required(employee: Employee) -> None:
    if not employee.mobile:
        raise _invalid(
            "mobile", "A person who logs in needs a mobile number: it is the login.",
            "যিনি লগইন করবেন তাঁর মোবাইল নম্বর লাগবে: এটিই লগইন।", "required",
        )  # fmt: skip


def _send_link(user: User, employee: Employee, page: str = notifiers.FIRST_LOGIN) -> bool:
    try:
        notifiers.get_notifier().send(user=user, employee=employee, link=page)
    except Exception:  # the account stays; an admin sends the link again
        logger.warning("login message not sent for %s", user.username, exc_info=True)
        return False
    return True


def _demo_only() -> None:
    if not getattr(settings, "BR_DEMO_MODE", False):
        raise _invalid(
            "password",
            "A password can only be set directly in demo mode.",
            "শুধু ডেমো মোডে পাসওয়ার্ড সরাসরি দেওয়া যায়।",
        )


def set_demo_password(user: User, password: str) -> None:
    """The password of a demo person. Real people choose their own; nobody else ever sets or sees it."""
    from apps.br_login import services_password  # br_login builds on this app

    _demo_only()
    services_password.store(user, password)


def create_login(
    employee: Employee,
    role_profiles: list[BrRoleProfile],
    *,
    extra_roles: list[Role] | None = None,
    actor: User | None = None,
    demo_password: str | None = None,
    username: str | None = None,
) -> LoginResult:
    """Give an employee a login: the user, membership, the roles, and a message with the page of the first login.
    `demo_password` (demo mode only) sets the password directly instead."""
    organization = employee.organization
    actor = actor or system_actor()
    core_actor = (
        system_actor()
    )  # core guards want core permissions; br.hrm.manage and its scope were checked (D-BR-017)
    if employee.user_id is not None:
        raise ConflictError("The employee already has a login.", message_bn="কর্মীর লগইন আছে।", code="has_login")
    if not employee.is_active:
        raise ConflictError("The employee is inactive.", message_bn="কর্মী নিষ্ক্রিয়।", code="inactive")
    roles = [p.role for p in role_profiles] + list(extra_roles or [])
    if not roles:
        raise _invalid("roles", "Choose at least one role.", "অন্তত একটি ভূমিকা বেছে নিন।", "required")
    for role in roles:
        if role.organization_id != organization.pk or not role.is_active:
            raise _invalid("roles", "Role not found.", "ভূমিকা পাওয়া যায়নি।", "not_found")
    _login_number_required(employee)
    if demo_password is not None:
        _demo_only()
    if username is not None and demo_password is None:
        raise _invalid(
            "username",
            "A sign-in name can only be chosen in demo mode.",
            "শুধু ডেমো মোডে সাইন-ইন নাম বেছে নেওয়া যায়।",
        )
    username = (username or username_for(employee)).lower()
    if not accounts_services.USERNAME_RE.match(username):
        raise _invalid("username", "The sign-in name is not valid.", "সাইন-ইন নাম ঠিক নয়।")
    if User.objects.filter(username=username).exists() and demo_password is None:
        raise _invalid("username", "This sign-in name is already used.", "সাইন-ইন নামটি ব্যবহৃত।", "duplicate")

    with transaction.atomic():
        user = accounts_services.ensure_user(username, _user_email(employee, username), employee.name_en)
        if not OrganizationMembership.objects.filter(user=user, organization=organization, is_active=True).exists():
            org_services.add_membership(core_actor, organization, user.pk, None)
        employee.user = user
        employee.updated_by = actor
        employee.save()
        for role in roles:
            if not RoleAssignment.objects.filter(user=user, role=role, is_active=True, br_acting__isnull=True).exists():
                rbac_services.assign_role(core_actor, organization, {"user": user.pk, "role": role.pk})
        if demo_password is not None:
            set_demo_password(user, demo_password)
        audit.record(
            actor, "br_org.login.created", employee,
            {"username": [None, username], "roles": [None, [r.code for r in roles]]},
            organization=organization, org_unit_id=employee.office.org_unit_id,
        )  # fmt: skip
    if demo_password is None:  # a demo seed tells nobody (and leaves no log rows to block `--reset`)
        _announce_login(employee, user, actor)
    sent = _send_link(user, employee) if demo_password is None else False
    return LoginResult(user, sent)


def _announce_login(employee: Employee, user: User, actor: User) -> None:
    """Tell the people the notification matrix names (the new user, the Admin) that a login was made (br_comms 2.3)."""
    _tell("br.user.created", employee, user, actor)
    _tell("br.role.assigned", employee, user, actor)


def _tell(event: str, employee: Employee, user: User, actor: User) -> None:
    from apps.br_comms.notify import services as notify

    notify.emit(
        event, office=employee.office, actor=actor, ref=("employee", str(employee.pk)),
        context={
            "subject_user_id": str(user.pk), "username": user.username,
            "person_bn": employee.name_bn or employee.name_en, "person_en": employee.name_en or employee.name_bn,
        },
    )  # fmt: skip


def _employee_of(user: User) -> Employee:
    employee = Employee.objects.filter(user=user).select_related("office", "organization").first()
    if employee is None:
        raise ConflictError(
            "This user is not an employee login.", message_bn="এটি কর্মীর লগইন নয়।", code="no_employee"
        )
    return employee


def reset_login(user: User, *, actor: User | None = None) -> bool:
    """Send the person the page for a new password. True when the message went out."""
    employee = _employee_of(user)
    if not user.is_active or not employee.is_active:
        raise ConflictError("The login is closed.", message_bn="লগইন বন্ধ।", code="inactive")
    sent = _send_link(user, employee, notifiers.FORGOTTEN)
    audit.record(
        actor, "br_org.login.reset", employee, {"link_sent": [None, sent]},
        organization=employee.organization, org_unit_id=employee.office.org_unit_id,
    )  # fmt: skip
    return sent


def deactivate_login(employee: Employee, *, actor: User | None = None) -> User:
    """Close the login; sessions end. The employee record stays."""
    if employee.user is None:
        raise ConflictError("The employee has no login.", message_bn="কর্মীর লগইন নেই।", code="no_login")
    actor = actor or system_actor()
    _not_own(employee, actor)
    user = accounts_services.deactivate_user(system_actor(), employee.user, organization=employee.organization)
    audit.record(
        actor, "br_org.login.deactivated", employee, {},
        organization=employee.organization, org_unit_id=employee.office.org_unit_id,
    )  # fmt: skip
    return user


def _not_own(employee: Employee, actor: User) -> None:
    """Core's own guard sees the system as the actor, so the rule is kept here."""
    if employee.user_id == actor.pk:
        raise ConflictError(
            "You cannot do this to your own login.", message_bn="নিজের লগইনে এটি করা যাবে না।", code="own_login"
        )


def activate_login(employee: Employee, *, actor: User | None = None) -> User:
    """Open a closed login again, with the roles it had."""
    if employee.user is None:
        raise ConflictError("The employee has no login.", message_bn="কর্মীর লগইন নেই।", code="no_login")
    if not employee.is_active:
        raise ConflictError("The employee is inactive.", message_bn="কর্মী নিষ্ক্রিয়।", code="inactive")
    user = accounts_services.reactivate_user(system_actor(), employee.user, organization=employee.organization)
    audit.record(
        actor or system_actor(), "br_org.login.activated", employee, {},
        organization=employee.organization, org_unit_id=employee.office.org_unit_id,
    )  # fmt: skip
    return user


@transaction.atomic
def change_roles(
    employee: Employee, role_profiles: list[BrRoleProfile], *, reach: Any, actor: User | None = None
) -> list[str]:
    """Give a person who has a login exactly these office roles (a new post, D-BR-109). Roles that are no office role,
    such as BR-ADMIN, stay. `reach` is the offices the caller manages: a role held elsewhere is not theirs to take."""
    actor = actor or system_actor()
    user = employee.user
    if user is None or not user.is_active:
        raise ConflictError("The login is closed.", message_bn="লগইন বন্ধ।", code="inactive")
    _not_own(employee, actor)
    if not role_profiles:
        raise _invalid("roles", "Choose at least one role.", "অন্তত একটি ভূমিকা বেছে নিন।", "required")
    wanted = {p.role_id: p.role for p in role_profiles}
    held = list(
        RoleAssignment.objects.select_for_update(of=("self",))
        .filter(
            organization=employee.organization,
            user=user,
            is_active=True,
            br_acting__isnull=True,
            role__br_profile__isnull=False,
        )
        .select_related("role__br_profile", "organization", "user")
    )
    gone = [a for a in held if a.role_id not in wanted]
    offices_of = dict(
        BrRoleProfile.objects.filter(role__in=[a.role_id for a in gone]).values_list("role_id", "office_id")
    )
    reachable = set(reach.values_list("pk", flat=True))
    if any(offices_of[a.role_id] not in reachable for a in gone):
        raise ConflictError(
            "The person holds a role in an office you do not manage. Ask the administrator.",
            message_bn="ব্যক্তির এমন অফিসে ভূমিকা আছে যা আপনার আওতায় নেই। অ্যাডমিনকে জানান।", code="role_out_of_reach",
        )  # fmt: skip
    have = {a.role_id for a in held}
    new = [role for pk, role in wanted.items() if pk not in have]
    for role in new:
        if role.organization_id != employee.organization_id or not role.is_active:
            raise _invalid("roles", "Role not found.", "ভূমিকা পাওয়া যায়নি।", "not_found")
        rbac_services.assign_role(system_actor(), employee.organization, {"user": user.pk, "role": role.pk})
    for assignment in gone:
        rbac_services.revoke_assignment(system_actor(), assignment)
    after = sorted(role.code for role in wanted.values())
    if new or gone:
        audit.record(
            actor, "br_org.login.roles", employee, {"roles": [sorted(a.role.code for a in held), after]},
            organization=employee.organization, org_unit_id=employee.office.org_unit_id,
        )  # fmt: skip
    if new:
        _tell("br.role.assigned", employee, user, actor)
    return after


# ---------------------------------------------------------------- CSV import
IMPORT_COLUMNS = (
    "employee_no", "name_bn", "name_en", "designation", "office", "gang", "staff_type", "mobile", "email"
)  # fmt: skip
IMPORT_REQUIRED = ("name_bn", "name_en", "designation", "office")


class ImportFileError(ValueError):
    """The file as a whole cannot be read (no header, a required column missing)."""


@dataclass
class RowError:
    line: int  # the line of the file (the header is line 1)
    field: str
    message: str


@dataclass
class ImportReport:
    created: int = 0
    errors: list[RowError] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def import_employees(text: str, *, actor: User | None = None, office_scope: Any = None) -> ImportReport:
    """Create employees from CSV text. Columns: `employee_no, name_bn, name_en, designation (code), office (key),
    gang (number, optional), staff_type (optional), mobile, email`. All rows are checked; if any row is wrong nothing
    is saved and every row error is reported. `office_scope` (a queryset of offices) limits which offices may be used.
    """
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    header = [h.strip().lower() for h in (reader.fieldnames or [])]
    if not header:
        raise ImportFileError("The file is empty.")
    missing = [c for c in IMPORT_REQUIRED if c not in header]
    if missing:
        raise ImportFileError(f"Missing column(s): {', '.join(missing)}. Columns are: {', '.join(IMPORT_COLUMNS)}.")
    unknown = [h for h in header if h and h not in IMPORT_COLUMNS]
    if unknown:
        raise ImportFileError(f"Unknown column(s): {', '.join(unknown)}. Columns are: {', '.join(IMPORT_COLUMNS)}.")
    organization = br_organization()
    designations = {d.code: d for d in Designation.objects.for_org(organization)}
    report = ImportReport()
    with transaction.atomic():
        for line, raw in enumerate(reader, start=2):
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
            try:
                with transaction.atomic():
                    _import_row(row, organization, designations, office_scope, actor)
                report.created += 1
            except ValidationFailed as error:
                detail = error.details[0] if error.details else {}
                report.errors.append(RowError(line, str(detail.get("field", "")), error.message))
            except ConflictError as error:
                report.errors.append(RowError(line, "", error.message))
        if report.errors:
            transaction.set_rollback(True)
            report.created = 0
    return report


def _import_row(
    row: dict[str, str], organization: Any, designations: dict[str, Designation], office_scope: Any, actor: User | None
) -> None:
    offices = Office.objects.for_org(organization) if office_scope is None else office_scope
    office = offices.filter(key=row.get("office", "")).first()
    if office is None:
        raise _invalid("office", f"Office {row.get('office', '')!r} not found.", "অফিস পাওয়া যায়নি।", "not_found")
    designation = designations.get(row.get("designation", "").upper())
    if designation is None:
        raise _invalid(
            "designation", f"Designation {row.get('designation', '')!r} not found.", "পদবি পাওয়া যায়নি।", "not_found"
        )
    gang = None
    if row.get("gang"):
        gang = Gang.objects.filter(office=office, number=_gang_number(row["gang"])).first()
        if gang is None:
            raise _invalid(
                "gang", f"Gang {row['gang']!r} not found in {office.key}.", "গ্যাং পাওয়া যায়নি।", "not_found"
            )
    create_employee(
        name_bn=row.get("name_bn", ""), name_en=row.get("name_en", ""), designation=designation, office=office,
        gang=gang, staff_type=(row.get("staff_type") or "").upper() or None, employee_no=row.get("employee_no"),
        mobile=row.get("mobile"), email=row.get("email"), actor=actor,
    )  # fmt: skip


def give_language(user: User) -> None:
    """A person with no saved choice starts in the railway's language. Core shows English for them, so choosing English
    was no change and was never saved, while their messages went out in Bangla (audit 10.2, D-BR-108)."""
    from core.accounts.models import UserPreferences

    UserPreferences.objects.get_or_create(
        user=user, defaults={"language": str(getattr(settings, "BR_DEFAULT_LANG", "bn"))}
    )


def on_employee_saved(sender: Any, instance: Employee, raw: bool = False, **kwargs: Any) -> None:
    if instance.user_id and not raw:
        assert instance.user is not None
        give_language(instance.user)
