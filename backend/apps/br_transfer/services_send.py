# ruff: noqa: E501
"""br_transfer: a transfer leaves the sending store. The keeper puts the items ready and names the carrier; the code of
the sending SSAE lets them go (`br_store/services_code.py`, the same rule as for a stock out). One challan and one gate
pass then stand for all lines, and the stock is on the way: usable in neither store."""

from __future__ import annotations

import uuid
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.br_comms.notify.services import emit
from apps.br_items.selectors import said_qty
from apps.br_org import services as org_services
from apps.br_org.models import OfficeStatus
from apps.br_store import services_code, services_memo
from apps.br_store.models import MemoKind
from apps.br_store.services_out import _invalid
from apps.inventory.models import StockTransfer
from apps.inventory.services import transfers as core
from apps.workflow.services import engine
from core.accounts.models import User
from core.common.exceptions import InvalidState, PermissionDeniedError
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from .models import TransferOrderInfo, TransferStage
from .services import (
    DISPATCH_PERM,
    DISPATCH_TYPE,
    _carrier,
    _in_reach,
    _info,
    _record,
    _words,
    lines_of,
)

PAPER_OWNER = "br_transfer.order"  # core files: the signed challan of a store that is not live
OPEN = (TransferStage.ORDERED, TransferStage.WAITING_DISPATCH, TransferStage.READY)


def summary(info: TransferOrderInfo) -> dict[str, str]:
    """What the SSAE reads next to the code: to which store, and what."""
    words, lines = _words(info), lines_of(info)
    count, first = len(lines), lines[0]
    return {
        "who_bn": words["destination_name_bn"], "who_en": words["destination_name_en"],
        "items_bn": f"{_bn(count)}টি মাল: {words['item_name_bn']} {said_qty(first.qty, first.item.base_uom, 'bn')}",
        "items_en": f"{count} item(s): {words['item_name_en']} {said_qty(first.qty, first.item.base_uom, 'en')}",
    }  # fmt: skip


def _bn(value: object) -> str:
    from core.common.digits import bangla_digits

    return bangla_digits(str(value))


def _code_paper(info: TransferOrderInfo) -> services_code.CodePaper:
    def keep(asked: dict[str, Any]) -> None:
        TransferOrderInfo.objects.filter(pk=info.pk).update(otp_challenges=asked)
        info.otp_challenges = asked

    pk = str(info.pk)
    return services_code.CodePaper(
        "TRANSFER_OUT", f"transfer:{pk}", ("br_transfer.order", pk), info.source, None, summary(info),
        info.otp_challenges, keep, in_charge_only=True,
    )  # fmt: skip


def _prepare(actor: User, organization: Organization, info: TransferOrderInfo, carrier: Any) -> None:
    if info.stage not in OPEN:
        raise InvalidState()
    info.carrier = _carrier(
        organization, carrier or info.carrier_id, required=True, offices=(info.source, info.destination)
    )
    engine.withdraw(actor, organization, DISPATCH_TYPE, info.pk)  # the old release step of an order before 13.6
    info.stage, info.prepared_by, info.updated_by = TransferStage.READY, actor, actor
    info.save()


@transaction.atomic
def request_otp(
    actor: User, organization: Organization, pk: uuid.UUID, carrier: Any = None, *, ip: str | None = None
) -> dict[str, Any]:
    """The items are ready and the carrier is named: the code goes to the sending SSAE."""
    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.source, DISPATCH_PERM)
    _prepare(actor, organization, info, carrier)
    answer = services_code.send(actor, _code_paper(info), ip=ip)
    _record(actor, "otp_sent", info, organization)
    return answer


def dispatch(
    actor: User, organization: Organization, pk: uuid.UUID, codes: dict[str, dict[str, str]] | None = None
) -> TransferOrderInfo:
    """Check the code, then post. Not one transaction with the check: a wrong code must still count as an attempt."""
    info = _info(organization, pk)
    _in_reach(actor, organization, info.source, DISPATCH_PERM)
    if info.stage != TransferStage.READY:
        raise InvalidState()
    services_code.check(actor, _code_paper(info), codes or {})
    return _dispatch(actor, organization, pk)


@transaction.atomic
def _dispatch(actor: User, organization: Organization, pk: uuid.UUID) -> TransferOrderInfo:
    info = _info(organization, pk, lock=True)  # a second click waits here and finds it gone
    if info.stage != TransferStage.READY:
        raise InvalidState()
    info.confirmed_by, info.confirmed_at = services_code.who_confirmed(info.otp_challenges) or (None, None)
    return _send(actor, organization, info)


def _send(actor: Any, organization: Organization, info: TransferOrderInfo) -> TransferOrderInfo:
    paper, receiver = ("transfer", info.pk), (info.destination.name_bn, info.destination.name_en)
    challan = services_memo.give(info.source, MemoKind.CHALLAN, paper, receiver, actor=actor).number
    if settings_selectors.get("br.gatepass.on_dispatch", org=organization):
        # the number of the challan, unless the Admin gave the gate passes of this store a number of their own
        info.gate_pass_no = challan
        if not services_memo.same_number(info.source, MemoKind.CHALLAN, MemoKind.GATE_PASS):
            info.gate_pass_no = services_memo.give(info.source, MemoKind.GATE_PASS, paper, receiver, actor=actor).number
    StockTransfer.objects.filter(pk=info.transfer_id).update(reference_no=challan)
    core.dispatch(org_services.system_actor(), organization, info.transfer_id, f"br-transfer-dispatch-{info.pk.hex}")
    info.challan_no, info.stage, info.updated_by = challan, TransferStage.IN_TRANSIT, actor
    info.dispatched_at, info.otp_challenges = timezone.now(), {}
    info.save()
    _record(actor, "dispatched", info, organization, challan_no=challan, gate_pass_no=info.gate_pass_no,
            confirmed_by=str(info.confirmed_by_id or ""))  # fmt: skip
    emit("br.transfer.dispatched", office=info.source, actor=actor, ref=("br_transfer.order", str(info.pk)),
         context={"extra_office_ids": [str(info.destination_id)], **_words(info), "office": info.source.display_code,
                  "subject_user_id": str(info.ordered_by_id)})  # fmt: skip
    return info


@transaction.atomic
def deny(actor: User, organization: Organization, pk: uuid.UUID) -> TransferOrderInfo:
    """The SSAE says "not my instruction": nothing leaves, the order stands and the keeper is told."""
    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.source, DISPATCH_PERM)
    if actor.pk not in {x.pk for x in services_code.in_charge(info.source)}:
        raise PermissionDeniedError()
    if info.stage != TransferStage.READY:
        raise InvalidState()
    keeper, words = str(info.prepared_by_id or ""), summary(info)
    info.stage, info.otp_challenges, info.prepared_by, info.updated_by = TransferStage.ORDERED, {}, None, actor
    info.save()
    _record(actor, "denied", info, organization)
    emit("br.direct_out.denied", office=info.source, actor=actor, ref=("br_transfer.order", str(info.pk)),
         context={"subject_user_id": keeper, **words})  # fmt: skip
    return info


@transaction.atomic
def dispatch_of_the_past(
    actor: User, organization: Organization, pk: uuid.UUID, carrier: Any = None
) -> TransferOrderInfo:
    """For the demo seeder only: a transfer that left long ago, with nobody left to answer a code. Refused outside demo
    mode."""
    if not getattr(settings, "BR_DEMO_MODE", False):
        raise PermissionDeniedError()
    info = _info(organization, pk, lock=True)
    _prepare(actor, organization, info, carrier)
    return _send(actor, organization, info)


# ---------------------------------------------------------------- a store that is not live
def closes_by_paper(info: TransferOrderInfo) -> bool:
    """The receiving store does not work in the system yet, so nobody there can count the items on the screen."""
    return info.stage == TransferStage.IN_TRANSIT and info.destination.status != OfficeStatus.LIVE


@transaction.atomic
def close_with_paper(actor: User, organization: Organization, pk: uuid.UUID) -> TransferOrderInfo:
    """The sending store has the challan back, signed, and attached it: the transfer is over. The items leave the books
    here; the receiving store counts them on its shelves in its opening stock."""
    from core.files.models import Attachment

    info = _info(organization, pk, lock=True)
    _in_reach(actor, organization, info.source, DISPATCH_PERM)
    if not closes_by_paper(info):
        raise InvalidState()
    papers = Attachment.objects.filter(
        organization=organization, owner_type=PAPER_OWNER, owner_id=info.pk, is_active=True
    )
    if not papers.exists():
        raise _invalid("paper", "Attach the signed challan first.", "আগে স্বাক্ষরিত চালান যুক্ত করুন।", "required")
    core.resolve_discrepancy(
        org_services.system_actor(), organization, info.transfer_id, core.WRITE_OFF, [], f"br-transfer-paper-{info.pk.hex}",
        reason_code="", remarks=f"স্বাক্ষরিত চালান {info.challan_no}",
    )  # fmt: skip
    for line in lines_of(info):
        line.qty_received, line.updated_by = line.qty, actor
        line.save()
    info.stage, info.closed_by_paper, info.received_at, info.updated_by = (
        TransferStage.CLOSED,
        True,
        timezone.now(),
        actor,
    )
    info.save()
    _record(actor, "closed_with_paper", info, organization, challan_no=info.challan_no)
    return info
