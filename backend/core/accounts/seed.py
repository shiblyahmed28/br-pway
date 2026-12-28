"""Demo users of the base organizations. They have no login number and no password, so they cannot sign in; the demo
people of BR (`apps.br_org.seeds`) can."""

from __future__ import annotations

from django.core.management.base import CommandError

from core.common.seeding import SeedContext, SeedResult, seeder

# (username, role label)
DEMO_USERS = (
    ("superadmin", "Super Admin"),
    ("orgadmin", "Organization Admin"),
    ("nazrul", "Store In-Charge"),
    ("abul", "Store Keeper"),
    ("moinal", "Store Keeper"),
    ("hossain", "Store Keeper"),
    ("kamrul", "Store Keeper"),
    ("sumi", "Supervisor"),
    ("rahima", "Requisitioner"),
    ("mgmt", "Management"),
    ("guard", "Gate Guard"),
    ("demo2admin", "Second Org Admin"),
)


@seeder("accounts", order=10)
def seed_users(ctx: SeedContext) -> SeedResult:
    from .models import User, UserPreferences, UserProfile

    created = 0
    for username, _role in DEMO_USERS:
        user, new = User.objects.get_or_create(
            username=username,
            defaults={
                "email": f"{username}@demo.invalid", "display_name": username.title(),
                "is_super_admin": username == "superadmin",
            },
        )  # fmt: skip
        UserProfile.objects.get_or_create(user=user)
        UserPreferences.objects.get_or_create(user=user)
        created += new
    return SeedResult(created=created, existing=len(DEMO_USERS) - created)


# ---------------------------------------------------------------- employees
RECEIVERS = (
    ("Md. Rafiqul Islam", "মোঃ রফিকুল ইসলাম", "Assistant Engineer"),
    ("Shahana Parvin", "শাহানা পারভীন", "Senior Officer"),
    ("Abdur Rahman", "আব্দুর রহমান", "Technician"),
    ("Nasrin Akter", "নাসরীন আক্তার", "Accounts Officer"),
    ("Kamal Uddin", "কামাল উদ্দিন", "Driver"),
    ("Farhana Yesmin", "ফারহানা ইয়াসমিন", "Office Assistant"),
    ("Jahangir Alam", "জাহাঙ্গীর আলম", "Foreman"),
    ("Sultana Razia", "সুলতানা রাজিয়া", "Data Entry Operator"),
    ("Mizanur Rahman", "মিজানুর রহমান", "Electrician"),
    ("Taslima Begum", "তাসলিমা বেগম", "Junior Officer"),
    ("Anwar Hossain", "আনোয়ার হোসেন", "Mechanic"),
    ("Rokeya Khatun", "রোকেয়া খাতুন", "Cleaner"),
    ("Shafiqul Karim", "শফিকুল করিম", "Assistant Manager"),
    ("Moushumi Das", "মৌসুমী দাস", "Programmer"),
    ("Delwar Hossain", "দেলোয়ার হোসেন", "Security Guard"),
    ("Salma Khanam", "সালমা খানম", "Store Assistant"),
    ("Habibur Rahman", "হাবিবুর রহমান", "Surveyor"),
    ("Lutfun Nahar", "লুৎফুন নাহার", "Nurse"),
    ("Imran Hasan", "ইমরান হাসান", "Network Engineer"),
    ("Pushpita Roy", "পুষ্পিতা রায়", "Research Officer"),
)
DEMO_BN = {
    "superadmin": "সুপার অ্যাডমিন",
    "orgadmin": "প্রতিষ্ঠান অ্যাডমিন",
    "nazrul": "নজরুল ইসলাম",
    "abul": "আবুল কালাম",
    "moinal": "মইনাল হোসেন",
    "hossain": "হোসেন আহমেদ",
    "kamrul": "কামরুল হাসান",
    "sumi": "সুমি আক্তার",
    "rahima": "রহিমা খাতুন",
    "mgmt": "ব্যবস্থাপনা কর্মকর্তা",
    "guard": "গেট গার্ড",
    "demo2admin": "দ্বিতীয় প্রতিষ্ঠান অ্যাডমিন",
}
DEMO_UNIT = {"orgadmin": "HO", "nazrul": "ACC", "abul": "ACC", "moinal": "ACC", "hossain": "ACC", "kamrul": "ACC",
             "sumi": "ICT", "rahima": "ICT", "mgmt": "HO", "guard": "CTG"}  # fmt: skip


@seeder("employees", order=30)
def seed_employees(ctx: SeedContext) -> SeedResult:
    """One employee per demo user (superadmin excluded: not an employee) plus 20 receivers without logins.

    The local user rows exist (the accounts seeder creates them), so `employee.user` is linked; a user created
    later is linked the next time the seeder runs (it is idempotent).
    """
    from core.organizations.models import Organization, OrgUnit

    from .models import Employee, User, UserProfile

    created = existing = 0

    def ensure(
        organization: Organization,
        number: str,
        name_en: str,
        name_bn: str,
        designation: str,
        unit_code: str | None,
        email: str = "",
    ) -> None:
        nonlocal created, existing
        unit = OrgUnit.objects.for_org(organization).filter(code=unit_code).first() if unit_code else None
        employee, was_created = Employee.objects.get_or_create(
            organization=organization,
            employee_no=number,
            defaults={
                "name_en": name_en,
                "name_bn": name_bn,
                "designation": designation,
                "org_unit": unit,
                "email": email,
            },
        )
        created, existing = created + was_created, existing + (not was_created)
        username = email.partition("@")[0]
        user = User.objects.filter(username=username).first() if username else None
        if user is not None:
            if employee.user_id is None:
                employee.user = user
                employee.save()
            profile = UserProfile.objects.filter(user=user, org_unit__isnull=True).first()
            if profile is not None and unit is not None:  # a user sits in the unit of their employee record
                profile.org_unit = unit
                profile.designation = profile.designation or designation
                profile.save()

    spectrum = Organization.objects.filter(code="SPECTRUM-DEMO").first()
    demo2 = Organization.objects.filter(code="DEMO-2").first()
    if spectrum is None or demo2 is None:
        raise CommandError("The organizations seeder must run first (it does, by order); is it missing?")
    for number, (username, role) in enumerate(DEMO_USERS, start=1):
        if username == "superadmin":
            continue
        organization = demo2 if username == "demo2admin" else spectrum
        ensure(
            organization,
            f"EMP-{number:04d}",
            username.title(),
            DEMO_BN[username],
            role,
            "HO" if username == "demo2admin" else DEMO_UNIT.get(username),
            email=f"{username}@demo.invalid",
        )
    for index, (name_en, name_bn, designation) in enumerate(RECEIVERS, start=101):
        ensure(spectrum, f"EMP-{index:04d}", name_en, name_bn, designation, ("ACC", "ICT", "CTG", "HO")[index % 4])
    return SeedResult(created=created, existing=existing)
