"""The states of a store: proposed, preparing, live, closed (docs/WORKFLOW.md, "Rollout").

The Admin turns each store live, one by one, once every check says yes. What must be in place is registered by the app
that knows it (`register_check`): the In-Charge here, the opening stock by `br_items`, the memo number by step 14.1.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.db import transaction
from django.utils import timezone

from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import ConflictError, ValidationFailed

from . import holders, phone
from .models import Employee, Office, OfficeStatus


@dataclass(frozen=True)
class Check:
    code: str
    name_en: str
    name_bn: str
    passed: Callable[[Office], bool]


_checks: dict[str, Check] = {}


def register_check(check: Check) -> None:
    _checks[check.code] = check


def _in_charge_named(office: Office) -> bool:
    """An SSAE is named and has a valid mobile number: the codes of the store go there."""
    people = [user.pk for user in holders.holders(office, "SSAE")]
    numbers = Employee.objects.filter(user__in=people, is_active=True).values_list("mobile", flat=True)
    return any(phone.normalise_mobile(number or "") for number in numbers)


register_check(
    Check("in_charge", "An SSAE with a valid mobile number", "সচল মোবাইল নম্বরসহ একজন এসএসএই", _in_charge_named)
)


def readiness(office: Office) -> list[dict[str, Any]]:
    """Every check with its answer, for the screen."""
    return [
        {"code": c.code, "name_en": c.name_en, "name_bn": c.name_bn, "ok": c.passed(office)}
        for c in sorted(_checks.values(), key=lambda c: c.code)
    ]


def next_status(office: Office, status: str) -> str:
    """The state an edit of the office may give: a store goes from proposed to preparing and back. Live and closed have
    steps of their own (`go_live`, `services.deactivate_office`)."""
    working = OfficeStatus.PREPARING if office.level.is_store else OfficeStatus.LIVE
    if status == office.status or (office.status != OfficeStatus.LIVE and status in (OfficeStatus.PROPOSED, working)):
        return status
    raise ValidationFailed(
        "Turn the store live, or close it, with the button for it.",
        message_bn="স্টোর চালু বা বন্ধ করতে নির্দিষ্ট বাটন ব্যবহার করুন।",
        details=[{"field": "status", "code": "invalid", "message": "Not a state an edit can give."}],
    )


@transaction.atomic
def go_live(office: Office, *, actor: User | None, checked: bool = True) -> Office:
    """Open a prepared store for stock work. `checked=False` is for the demo seed only: its stores have a history but no
    people, and it never runs on a real install."""
    office = Office.objects.select_for_update(of=("self",)).select_related("level").get(pk=office.pk)
    if office.status == OfficeStatus.LIVE:
        return office
    if not office.level.is_store or office.status != OfficeStatus.PREPARING:
        raise ConflictError(
            "Only a store in preparation can go live.",
            message_bn="শুধু প্রস্তুতিতে থাকা স্টোর চালু করা যায়।",
            code="not_preparing",
        )
    missing = [c for c in readiness(office) if not c["ok"]] if checked else []
    if missing:
        raise ConflictError(
            "The store is not ready: " + "; ".join(c["name_en"] for c in missing) + ".",
            message_bn="স্টোরটি প্রস্তুত নয়: " + "; ".join(c["name_bn"] for c in missing) + "।",
            code="not_ready",
        )
    office.status, office.live_since, office.updated_by = OfficeStatus.LIVE, timezone.now(), actor
    office.save(update_fields=["status", "live_since", "updated_by", "updated_at"])
    audit.record(
        actor, "br_org.office.live", office, {"status": [OfficeStatus.PREPARING, OfficeStatus.LIVE]},
        organization=office.organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
    return office


# ---------------------------------------------------------------- stock
def on_posted(txn: Any, original: Any, actor: Any) -> None:
    """Runs inside every stock posting. Only a live store moves stock; one in preparation takes its opening stock."""
    office = Office.objects.filter(warehouse_id=txn.warehouse_id).first()
    if office is None or office.status == OfficeStatus.LIVE:
        return
    kind = original.txn_type if original is not None else txn.txn_type
    if office.status == OfficeStatus.PREPARING and kind == "OPENING":
        return
    if kind == "ADJUSTMENT" and txn.source_doc_type == "inventory.stocktransfer":
        return  # a transfer to this store ends with the signed challan: only what was on the way leaves the books
    raise ValidationFailed(
        f"{office.name_en} is not live yet, so it cannot move stock.",
        message_bn=f"{office.name_bn} এখনো চালু হয়নি, তাই মালামাল ওঠানামা করা যাবে না।",
        details=[{"field": "office", "code": "store_not_live", "message": "The store is not live."}],
    )
