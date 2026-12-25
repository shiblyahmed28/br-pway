# ruff: noqa: E501
"""BR store settings seeds. Work types are configuration (kept on `seed_br_demo --reset`); the Cumilla limit is demo data."""

from decimal import Decimal

from django.conf import settings

from apps.br_org import services as org_services
from apps.br_org.models import Office
from apps.br_org.seeding import SeedContext, br_seed
from apps.masterdata.models import Item
from core.accounts.models import User
from core.common.exceptions import NotFoundError

from . import services
from .models import IssueLimit, WorkType

WORK_TYPES = (
    ("DEFECTIVE_REPLACEMENT", "অকেজো বদলী", "Replace defective"),
    ("MISSING_FILL", "মিসিং পূরণ", "Fill missing"),
    ("ROUTINE_MAINTENANCE", "নিয়মিত রক্ষণাবেক্ষণ", "Routine maintenance"),
    ("EMERGENCY_REPAIR", "জরুরি মেরামত", "Emergency repair"),
    ("ACCIDENT_RELIEF", "দুর্ঘটনা/রিলিফ", "Accident / relief"),
    ("OFFICE_USE", "দাপ্তরিক ব্যবহার", "Office use"),
)
CML_STORE = "SSAE/WAY-CML"
ERC_NAME = (
    "ইলাস্টিক রেল ক্লিপ ৯০ পাঃ এ"  # the demo limit: 500 per issue, 4000 per month, then AEN/SAEN, then DEN above x3
)
DEMO_TIERS = [{"over_factor": "1", "resolver": "sub_division"}, {"over_factor": "3", "resolver": "division"}]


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
# Settings, Number series (TBD (ask): the format Bangladesh Railway wants).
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


@br_seed(order=70, name="cumilla_limit")
def seed_cumilla_limit(ctx: SeedContext) -> None:
    organization = org_services.br_organization()
    office = Office.objects.filter(organization=organization, key=CML_STORE, warehouse__isnull=False).first()
    item = Item.objects.filter(organization=organization, name_bn=ERC_NAME).order_by("code").first()
    if office is None or item is None:
        return  # the organogram or the item list is not seeded (the tests seed the organogram only)
    if IssueLimit.objects.filter(office=office, item=item, is_active=True).exists():
        ctx.result.existing += 1
        return
    row = services.save_limit(
        _actor(), organization, office,
        {"item": item.pk, "per_issue_qty": Decimal(500), "per_month_qty": Decimal(4000), "tiers": DEMO_TIERS},
    )  # fmt: skip
    ctx.record(row)
    ctx.result.created += 1
