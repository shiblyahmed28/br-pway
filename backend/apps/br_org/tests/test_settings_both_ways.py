"""11.3: settings that no older test turned both ways. `test_master_settings` checks that none is forgotten."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from django.utils import timezone

from apps.br_comms import otp
from apps.br_comms import services as comms_services
from apps.br_comms.models import Delivery, OtpChallenge, SmsOutbox
from apps.br_comms.notify import services as notify_services
from apps.br_comms.tests.helpers import make_person
from apps.br_items.tests.world import build_store
from apps.br_map import selectors as map_selectors
from apps.br_org.tests.test_scope import office
from apps.br_purchase import services as purchase_services
from apps.br_purchase.models import PurchaseRequisition
from apps.br_reports import services as return_services
from apps.br_reports.models import MonthlyReturn
from apps.br_store import policy
from apps.br_store import services as store_services
from apps.br_store.settings_defs import TXN_TYPES
from apps.br_transfer.tests.test_transfer import lab  # noqa: F401
from apps.inventory.services import reorder, units
from apps.inventory.tests.test_reorder import road, watched  # noqa: F401
from apps.inventory.tests.test_requisition_fulfilment import SLOTS, store  # noqa: F401
from apps.workflow.models import ApprovalInstance, Requisition
from apps.workflow.services import fulfilment
from core.common.exceptions import ValidationFailed
from core.settings_registry import services as settings_services

pytestmark = pytest.mark.django_db


def put(org: Any, key: str, value: Any) -> None:
    settings_services.set_value(None, key, value, organization=org)


# ---------------------------------------------------------------- approvals
@pytest.mark.setting(
    "br.enforce.incharge_direct_out", "br.enforce.incharge_direct_in", "br.enforce.incharge_pool_move",
    "br.enforce.incharge_damage", "br.enforce.incharge_audit_adj", "br.enforce.incharge_opening",
    "br.enforce.incharge_return", "br.enforce.incharge_transfer_dispatch", "br.enforce.incharge_in_*",
)  # fmt: skip
@pytest.mark.parametrize("txn", TXN_TYPES)
def test_the_incharge_switch_of_every_kind_of_paper(org, txn):
    cml, lkm = office(org, "SSAE/WAY-CML"), office(org, "SSAE/WAY-LKM")
    for general in (False, True):
        put(org, f"br.enforce.incharge_{txn}", general)
        assert policy.incharge_required(lkm, txn) is general
        for own in (True, False, None):
            store_services.save_override(None, org, cml, txn, incharge=own, inspection=None)  # type: ignore[arg-type]
            assert policy.incharge_required(cml, txn) is (general if own is None else own)
            assert policy.incharge_required(lkm, txn) is general


@pytest.mark.setting("br.chain.opening", "br.chain.damage", "br.chain.audit_adj", "br.chain.over_limit")
@pytest.mark.parametrize("kind", policy.CHAINS)
def test_the_chain_of_every_kind_of_paper(org, kind):
    cml = office(org, "SSAE/WAY-CML")
    for steps in (["sub_division"], ["sub_division", "division"]):
        put(org, policy.CHAINS[kind][0], ",".join(steps))
        assert [c for c in policy.chain_for(kind, cml) if c != policy.INCHARGE] == steps


@pytest.mark.setting("br.chain.pr")
def test_the_chain_of_a_purchase_requisition(org):
    pr = PurchaseRequisition(organization=org, office=office(org, "SSAE/WAY-CML"))
    assert purchase_services.chain_for(org, pr) == ["sub_division", "division"]
    put(org, "br.chain.pr", "division")
    assert purchase_services.chain_for(org, pr) == ["division"]


# ---------------------------------------------------------------- monthly return
@pytest.mark.setting("br.return.due_day")
def test_the_due_day_of_the_monthly_return(org):
    assert return_services.due_date(org, 2026, 11) == date(2026, 12, 20)
    put(org, "br.return.due_day", 25)
    assert return_services.due_date(org, 2026, 11) == date(2026, 12, 25)


@pytest.mark.setting("br.return.reminder_days_before")
def test_the_days_of_the_return_reminder(org):
    world = build_store(org)
    MonthlyReturn.objects.create(
        organization=org, office=world.office, year=2026, month=11, due_on=date(2026, 12, 20),
        drafted_at=timezone.now(),
    )  # fmt: skip
    ten_days_left = date(2026, 12, 10)
    assert return_services.remind_all(ten_days_left) == 0  # the default is 5 days
    put(org, "br.return.reminder_days_before", 10)
    assert return_services.remind_all(ten_days_left) == 1


@pytest.mark.setting("br.chain.return_reopen")
def test_who_reopens_a_month(org):
    assert return_services._chain(org) == ["division"]
    put(org, "br.chain.return_reopen", "sub_division,division")
    assert return_services._chain(org) == ["sub_division", "division"]


# ---------------------------------------------------------------- transfer, map
@pytest.mark.setting("br.gatepass.on_dispatch")
def test_a_dispatch_makes_a_gate_pass_or_not(org, lab):  # noqa: F811
    lab.incharge_off()
    numbers = []
    for on in (True, False):
        put(org, "br.gatepass.on_dispatch", on)
        sent = lab.go(lab.made(10)["id"], "dispatch", "sk_lkm", {"carrier": str(lab.man.pk)}).json()
        assert sent["stage"] == "IN_TRANSIT" and sent["challan_no"]
        numbers.append(sent["gate_pass_no"])
    assert numbers[0].startswith("GP") and not numbers[1]


@pytest.mark.setting("br.map.default_view")
def test_where_the_map_opens(org):
    assert map_selectors.config(org)["default_view"] == "bangladesh"
    put(org, "br.map.default_view", "my_area")
    assert map_selectors.config(org)["default_view"] == "my_area"


# ---------------------------------------------------------------- messages
@pytest.mark.setting("br.otp.mobile_signin_enabled")
def test_the_code_of_the_app_sign_in(org):
    person = make_person(org)
    otp.OtpService().send("MOBILE_SIGNIN", user=person)
    assert OtpChallenge.objects.filter(purpose="MOBILE_SIGNIN").count() == 1
    put(org, "br.otp.mobile_signin_enabled", False)
    with pytest.raises(ValidationFailed):
        otp.OtpService().send("MOBILE_SIGNIN", user=make_person(org))


@pytest.mark.setting("br.sms.sender")
def test_the_sender_of_an_sms(org):
    comms_services.send_sms("01911000456", "one")
    put(org, "br.sms.sender", "RAILWAY")
    comms_services.send_sms("01911000456", "two")
    assert dict(SmsOutbox.objects.values_list("text", "sender")) == {"one": "BR PWAY", "two": "RAILWAY"}


@pytest.mark.setting("br.email.daily_cap")
def test_the_daily_cap_of_emails(org):
    assert comms_services.daily_cap() == 450
    put(org, "br.email.daily_cap", 1)
    assert comms_services.daily_cap() == 1


@pytest.mark.setting("br.notify.body_retention_days")
def test_how_long_the_text_of_a_message_is_kept(org):
    row = Delivery.objects.create(
        event_code="br.return.reminder", event_id=uuid.uuid4(), channel="EMAIL", subject="s", body="text"
    )
    later = timezone.now() + timedelta(days=200)
    put(org, "br.notify.body_retention_days", 0)  # 0: keep everything
    assert notify_services.purge_old_bodies(later) == 0
    put(org, "br.notify.body_retention_days", 180)
    assert notify_services.purge_old_bodies(later) == 1
    row.refresh_from_db()
    assert row.body == ""


# ---------------------------------------------------------------- the base
@pytest.mark.setting("inventory.expiry_alert_days")
def test_the_days_of_the_expiry_alert(two_orgs, road):  # noqa: F811
    world, today = road.world, timezone.localdate()
    milk = world.new_item("Milk", tracking_mode="LOT")
    lot = units.create_lot(
        world.actor, world.org, {"item": milk.pk, "lot_no": "FAR", "expiry_date": today + timedelta(days=60)}
    )
    world.post("RECEIPT", world.line(3, item=milk, target=world.a, lot_id=lot.pk))
    assert reorder.announce_expiring(today) == 0  # the default is 30 days
    put(world.org, "inventory.expiry_alert_days", 90)
    assert reorder.announce_expiring(today) == 1


@pytest.mark.setting("workflow.reservation_expiry_days")
def test_how_long_an_approved_requisition_holds_stock(store):  # noqa: F811
    assert store.approved("5")["expires_at"]
    store.set("workflow.reservation_expiry_days", 0)
    assert store.approved("5")["expires_at"] is None


@pytest.mark.setting("workflow.collection_reminder_hours")
def test_when_the_collector_is_reminded(store):  # noqa: F811
    made = store.approved("5")
    start = timezone.now() + timedelta(hours=48)
    slot = store.call(store.keeper, "post", SLOTS, {
        "warehouse": str(store.world.warehouse.pk), "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(hours=1)).isoformat(),
    })  # fmt: skip
    assert store.post(made, "slot", {"slot": slot.json()["id"]}, user=store.asker).status_code == 200
    assert fulfilment.remind_collections() == 0  # the default is 24 hours
    store.set("workflow.collection_reminder_hours", 72)
    assert fulfilment.remind_collections() == 1
    assert Requisition.objects.get(pk=made["id"]).reminded_at and ApprovalInstance.objects.exists()
