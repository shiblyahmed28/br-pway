# ruff: noqa: E501
"""BR store settings seeds. Work types are configuration (kept on `seed_br_demo --reset`); the Cumilla limit is demo data."""

from datetime import date
from decimal import Decimal

from django.conf import settings

from apps.br_org import services as org_services
from apps.br_org.demo_cast import cast
from apps.br_org.models import Office
from apps.br_org.seeding import SeedContext, br_seed
from apps.masterdata.models import Item
from core.accounts.models import User
from core.common.exceptions import NotFoundError

from . import services, services_limits, services_memo
from .models import LimitPost, MemoAssignment, MemoKind, PostLimit, WorkType

WORK_TYPES = (
    ("DEFECTIVE_REPLACEMENT", "অকেজো বদলী", "Replace defective"),
    ("MISSING_FILL", "মিসিং পূরণ", "Fill missing"),
    ("ROUTINE_MAINTENANCE", "নিয়মিত রক্ষণাবেক্ষণ", "Routine maintenance"),
    ("EMERGENCY_REPAIR", "জরুরি মেরামত", "Emergency repair"),
    ("ACCIDENT_RELIEF", "দুর্ঘটনা/রিলিফ", "Accident / relief"),
    ("OFFICE_USE", "দাপ্তরিক ব্যবহার", "Office use"),
)
ERC_NAME = "ইলাস্টিক রেল ক্লিপ ৯০ পাঃ এ"  # the demo limit: 500 per issue, 4000 per month


def _actor() -> User:
    actor = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
    if actor is None:
        raise NotFoundError()
    return actor


@br_seed(order=17, name="work_types")
def seed_work_types(ctx: SeedContext) -> None:
    organization = org_services.br_organization()
    for sort, (code, name_bn, name_en) in enumerate(WORK_TYPES, start=1):
        if WorkType.objects.filter(organization=organization, code=code).exists():
            ctx.result.existing += 1
            continue
        services.save_work_type(
            _actor(), organization, {"code": code, "name_bn": name_bn, "name_en": name_en, "sort": sort}
        )
        ctx.result.created += 1


@br_seed(order=18, name="requisition_delegation")
def seed_requisition_delegation(ctx: SeedContext) -> None:
    """The In-Charge forwards a requisition up by handing the approval to the sub-division (core's delegation)."""
    from core.settings_registry import services as settings_services

    settings_services.set_value(None, "workflow.allow_delegation", True, organization=org_services.br_organization())
    ctx.result.created += 1


# Numbered per store in the demo, as the mockup prints them (CH/<store>/2026/0412). An install chooses its own in
# Settings, Number series.
PER_STORE = (("br.challan", "CH"), ("inventory.issue", "ISS"), ("inventory.receipt", "RCV"))
PER_STORE_PATTERN = "{PREFIX}/{WH}/{YYYY}/{SEQ:4}"


@br_seed(order=19, name="numbers_per_store")
def seed_numbers_per_store(ctx: SeedContext) -> None:
    from core.settings_registry import services as settings_services
    from core.settings_registry.models import NumberSeries

    organization = org_services.br_organization()
    for doc_type, prefix in PER_STORE:
        series = NumberSeries.objects.filter(organization=organization, doc_type=doc_type).first()
        if series is None:
            settings_services.create_series(
                _actor(), organization, {"doc_type": doc_type, "prefix": prefix, "pattern": PER_STORE_PATTERN}
            )
            ctx.result.created += 1
        elif series.pattern != PER_STORE_PATTERN and getattr(settings, "BR_DEMO_MODE", False):
            settings_services.update_series(_actor(), series, {"pattern": PER_STORE_PATTERN})
            ctx.result.created += 1
        else:
            ctx.result.existing += 1


@br_seed(order=26, name="memo_numbers")
def seed_memo_numbers(ctx: SeedContext) -> None:
    """Demo memo numbers, one per store, in the shape of the real challan of Tongi, whose number is the real one. The
    office part of the others is made up (101, 102, ...) until BR gives them. Never on a real install."""
    if not settings.BR_DEMO_MODE:
        return
    organization = org_services.br_organization()
    stores = Office.objects.filter(organization=organization, level__is_store=True, warehouse__isnull=False)
    for n, office in enumerate(stores.order_by("key"), start=101):
        if MemoAssignment.objects.filter(office=office).exists():
            ctx.result.existing += 1
            continue
        number = "207" if office.name_en.endswith("Tongi") else str(n)
        parts = {"ministry": "54", "department": "01", "area": "0000", "office": number,
                 "subject": "53", "serial": "003", "year": "23"}  # fmt: skip
        row = services_memo.save_number(
            _actor(), organization, office,
            {"kind": MemoKind.MAIN, "digits": 18, "parts": parts, "valid_from": date(2025, 1, 1), "reason": "Demo"},
        )  # fmt: skip
        ctx.record(row.file)
        ctx.record(row)  # after its file: `--reset` deletes the newest first
        ctx.result.created += 1


@br_seed(order=70, name="cumilla_limit")
def seed_cumilla_limit(ctx: SeedContext) -> None:
    organization = org_services.br_organization()
    office = Office.objects.filter(organization=organization, key=cast().main_key, warehouse__isnull=False).first()
    item = Item.objects.filter(organization=organization, name_bn=ERC_NAME).order_by("code").first()
    if office is None or item is None:
        return  # the organogram or the item list is not seeded (the tests seed the organogram only)
    if PostLimit.objects.filter(office=office, item=item, is_active=True).exists():
        ctx.result.existing += 1
        return
    for post in LimitPost.values:  # one figure for every post, as the limits of the first build were copied (0017)
        row = services_limits.save_limit(
            _actor(), organization, office,
            {"post": post, "item": item.pk, "per_issue": Decimal(500), "per_month": Decimal(4000)},
        )  # fmt: skip
        ctx.record(row)
    ctx.result.created += 1
