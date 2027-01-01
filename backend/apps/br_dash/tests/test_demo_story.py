"""10.1: the demo story, told in one process for the three stores of the story and one more."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import Sum
from django.utils import timezone

from apps.br_comms.models import Delivery, DeliveryStatus, NotifyChannel
from apps.br_dash import demo_story
from apps.br_dash.demo_story import ERC, FIXED, HELPER, MAIN, PLATE
from apps.br_dash.models import DailySnapshot
from apps.br_items.models import CleanupBatch, CleanupGroup
from apps.br_org import demo_cast, seeding, seeding_clear
from apps.br_org import services as org_services
from apps.br_org.models import Employee, Office
from apps.br_org.tests.found import found
from apps.br_purchase.models import PurchaseRequisition
from apps.br_reports.models import MonthlyReturn
from apps.br_store import services_out
from apps.br_store.models import BrIssueInfo, BrReqInfo, WorkType
from apps.br_transfer.models import TransferOrderInfo, TransferStage
from apps.inventory.models import InventoryBalance, InventoryMovement, InventoryTransaction
from apps.masterdata.models import Item
from core.audit.models import AuditLog
from core.common.exceptions import PermissionDeniedError
from core.organizations.models import Organization

pytestmark = pytest.mark.django_db
CML, LKM, FNI = demo_cast.DEMO.main_key, demo_cast.DEMO.helper_key, demo_cast.DEMO.outsider_key


@pytest.fixture
def items(org, settings):
    """The organogram of the test database, with the people and the clean item list."""
    settings.BR_DEMO_MODE = settings.BR_SEED_ITEMS = settings.BR_SEED_HISTORY = True
    for step in ("work_types", "requisition_delegation", "item_masters", "items_clean"):
        call_command("seed_br_demo", "--only", step, stdout=StringIO())
    return org


@pytest.fixture
def told(items, monkeypatch):
    """One full month and the current one, for four stores."""
    every = demo_story.stores
    keys = {CML, LKM, FNI, every(items)[0].key}
    monkeypatch.setattr(demo_story, "stores", lambda organization: [o for o in every(organization) if o.key in keys])
    small = replace(demo_cast.DEMO, months=1, lines_a_month=40)
    monkeypatch.setitem(demo_cast.PROFILES, "demo", small)
    monkeypatch.setattr(demo_cast, "_active", small)  # put back at the end
    call_command("seed_br_demo", "--only", "history", stdout=StringIO())
    return items


def on_hand(key, name):
    office = Office.objects.get(key=key)
    rows = InventoryBalance.objects.filter(warehouse=office.warehouse, item__name_bn=name)
    return rows.aggregate(t=Sum("on_hand"))["t"]


def test_the_story_ends_on_the_quantities_of_the_demo(told):
    for key, part in ((CML, MAIN), (LKM, HELPER)):
        for name, (today, _, _) in FIXED[part].items():
            assert on_hand(key, name) == D(today), (key, name)
    assert on_hand(CML, PLATE) == 12 and on_hand(LKM, PLATE) == 184  # requirements, section 2, step 7
    assert not InventoryBalance.objects.filter(on_hand__lt=0).exists()
    assert not InventoryBalance.objects.filter(value__lt=0).exists()


def test_history_lies_in_the_past_and_went_through_the_papers(told):
    now = timezone.now()
    assert not InventoryMovement.objects.filter(posted_at__gt=now).exists()
    assert InventoryMovement.objects.filter(posted_at__lt=now - timedelta(days=20)).exists()
    issues = BrIssueInfo.objects.filter(office__key=CML)
    assert issues.filter(stage="POSTED").exclude(challan_no="").count() >= 5
    first = found(issues.order_by("created_at").first())
    this_month = timezone.localtime(now).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    assert first.created_at < this_month  # the lists and reports go by the creation time
    logged = AuditLog.objects.filter(object_id=first.document_id, action="br_store.direct_out.posted").first()
    assert logged is not None and logged.at < this_month
    assert DailySnapshot.objects.filter(office__key=CML, issues_qty__gt=0).exists()


def test_open_work_waits_at_cumilla(told):
    states = set(BrReqInfo.objects.values_list("requisition__state", flat=True))
    assert states == {"COMPLETED", "APPROVED", "PENDING_APPROVAL"}
    stages = set(TransferOrderInfo.objects.values_list("stage", flat=True))
    assert stages == {TransferStage.RECEIVED, TransferStage.IN_TRANSIT}
    assert PurchaseRequisition.objects.filter(office__key=CML).count() == 2


def test_returns_of_last_month_cumilla_still_a_draft(told):
    rows = {r.office.key: r for r in MonthlyReturn.objects.select_related("office")}
    assert set(rows) >= {CML, LKM, FNI}
    assert rows[CML].status == "DRAFT"
    for row in rows.values():
        late = row.due_on < timezone.localdate()
        assert row.status == "LOCKED" or row.office.key == CML or row.status == ("NOT_SUBMITTED" if late else "DRAFT")


def test_every_return_adds_up(told):
    """14.3: opening + receipts - issues = closing = the next opening, for each store and month of the story."""
    out = StringIO()
    call_command("br_return_check", stdout=out)
    assert "Returns verified" in out.getvalue()


def test_nothing_is_sent_to_anybody(told, mailoutbox):
    assert mailoutbox == []
    sent = Delivery.objects.exclude(channel=NotifyChannel.IN_APP)
    assert not sent.exclude(status=DeliveryStatus.SKIPPED).exists()
    assert Delivery.objects.filter(channel=NotifyChannel.IN_APP).exists()


def test_told_once_only_and_the_same_every_time(told):
    count = InventoryMovement.objects.count()
    call_command("seed_br_demo", "--only", "history", stdout=StringIO())
    assert InventoryMovement.objects.count() == count
    fish = Item.objects.get(name_bn=PLATE)
    junk = Item.objects.create(
        organization=told, code="PW-99999", name_en="E2E clip x", name_bn="x", category=fish.category,
        item_type=fish.item_type, base_uom=fish.base_uom, purchase_uom=fish.base_uom, issue_uom=fish.base_uom,
    )  # fmt: skip
    batch = CleanupBatch.objects.create(organization=told, source_name="e2e")
    CleanupGroup.objects.create(
        organization=told, batch=batch, key="x", name_bn="x", group_code="FAST", item=junk, merge_item=junk
    )  # a clean-up that made the test item: its group points at it
    template = Employee.objects.filter(organization=told, user__isnull=False).first()
    assert template is not None
    guest = Employee.objects.create(
        organization=told, name_bn="পরীক্ষা", name_en="Test Keeper 1234567", office=template.office,
        mobile="01811234567", email="guest@example.test", staff_type=template.staff_type,
        designation=template.designation,
    )  # fmt: skip
    walker = Employee.objects.create(
        organization=told,
        name_bn="পরীক্ষা",
        name_en="Manual Test Mate",
        office=template.office,
        mobile="01811234568",
        email="walker@example.test",
        staff_type=template.staff_type,
        designation=template.designation,
    )  # fmt: skip  (made by a walk in the browser)
    test_type = WorkType.objects.create(
        organization=told, code="E2E123456", name_bn="E2E", name_en="E2E", is_active=False
    )
    before = {(b.warehouse_id, b.item_id): b.on_hand for b in InventoryBalance.objects.filter(status__code="AVAILABLE")}
    seeding_clear.clear_business_data()
    guest.refresh_from_db()
    walker.refresh_from_db()
    assert walker.is_active is False
    assert not WorkType.objects.filter(pk=test_type.pk).exists()  # a work type of a browser test is removed
    assert WorkType.objects.filter(organization=told, code="MISSING_FILL").exists()  # the real ones stay
    assert guest.is_active is False and template.pk != guest.pk  # a person is never deleted, only made inactive
    template.refresh_from_db()
    assert template.is_active  # the demo people are not touched
    assert not InventoryMovement.objects.exists() and not BrIssueInfo.objects.exists()
    assert not Item.objects.filter(pk=junk.pk).exists() and Item.objects.filter(pk=fish.pk).exists()
    assert Office.objects.filter(key=CML).exists() and Item.objects.filter(name_bn=ERC).exists()
    call_command("seed_br_demo", "--only", "history", stdout=StringIO())
    after = {(b.warehouse_id, b.item_id): b.on_hand for b in InventoryBalance.objects.filter(status__code="AVAILABLE")}
    assert after == before


def test_clearing_refuses_outside_demo_mode_and_with_stock_of_others(told, settings):
    settings.BR_DEMO_MODE = False
    with pytest.raises(CommandError, match="BR_DEMO_MODE is false"):
        call_command("seed_br_demo", "--fresh", stdout=StringIO())
    assert InventoryMovement.objects.exists()
    settings.BR_DEMO_MODE = True
    stranger = Organization.objects.create(code="OTHER", name_en="Other")
    MonthlyReturn.objects.filter(office__key=FNI).update(organization=stranger)
    with pytest.raises(seeding.SeedError, match="another organisation has rows in br_reports_monthlyreturn"):
        seeding_clear.clear_business_data()
    assert InventoryMovement.objects.exists()


def test_an_issue_of_the_past_is_for_the_demo_only(org, settings):
    settings.BR_DEMO_MODE = False
    with pytest.raises(PermissionDeniedError):
        services_out.issue_of_the_past(None, org, Office.objects.get(key=CML), {})  # type: ignore[arg-type]


def test_an_office_added_by_hand_gets_no_story(org):
    """After step 1 of the demo and a reset, the test office had three months of stock."""
    before = [o.key for o in demo_story.stores(org)]
    assert CML in before and FNI in before
    model = Office.objects.get(key=CML)
    added = org_services.create_office(
        level=model.level, parent=model.parent, display_code="ZZT", name_bn="পরীক্ষা", name_en="Test"
    )  # fmt: skip
    assert added.warehouse_id is not None and [o.key for o in demo_story.stores(org)] == before


def test_a_real_installation_gets_no_invented_stock(org, settings):
    """Audit 10.1: opening stock was written before the first issue was refused, and the ledger keeps it for ever."""
    settings.BR_SEED_HISTORY, settings.BR_DEMO_MODE = True, False
    with pytest.raises(seeding.SeedError, match="BR_DEMO_MODE"):
        seeding.run("history")
    assert not InventoryTransaction.objects.exists()


def test_challans_are_numbered_per_store_in_the_demo(org, settings):
    from core.settings_registry.models import NumberSeries

    settings.BR_DEMO_MODE = True
    for _ in range(2):  # the second run changes nothing
        seeding.run("numbers_per_store")
    assert NumberSeries.objects.get(organization=org, doc_type="br.challan").pattern == "{PREFIX}/{WH}/{YYYY}/{SEQ:4}"


def test_an_unknown_profile_is_refused(org):
    with pytest.raises(CommandError, match="invalid choice"):
        call_command("seed_br_demo", "--profile", "nobody", stdout=StringIO())
