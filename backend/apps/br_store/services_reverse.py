"""br_store: the reversal of a posted paper (docs/WORKFLOW.md, "Rules for all approvals"; D-BR-128).

A store asks with a reason; the AEN/SAEN answers (rulebook `reversal`). The approval posts the exact opposite through
`inventory/services/posting.py`; the paper, its reversal and the request all stay and point at each other. Nothing is
deleted or changed. What the paper had set in motion is undone with it: the challan no longer counts in the monthly
limit, a purchase requisition is short again, a requisition waits for its items again.

Not here: opening stock (a count corrects it) and transfers (they belong to two stores)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.db import IntegrityError, transaction

from apps.br_org.models import Office
from apps.inventory.models import InventoryTransaction, TransactionState
from apps.inventory.services import posting
from apps.workflow import registry as workflow_registry
from apps.workflow.services import engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import InvalidState, NotFoundError, PermissionDeniedError
from core.organizations.models import Organization

from . import hooks, rulebook, selectors_memo, services_memo
from .models import (
    AuditSheet,
    AuditStage,
    BrDamage,
    BrIssueInfo,
    BrReceiptInfo,
    BrReqIssue,
    BrReturn,
    DamageStage,
    IssueStage,
    MoveStage,
    PoolTransfer,
    ReceiptKind,
    ReceiptStage,
    ReversalRequest,
    ReversalStage,
)
from .selectors import live_returns, standing
from .services_out import _invalid

APPROVAL_TYPE = "br_reversal"
ASK, APPROVE = "br.reversal.ask", "br.reversal.approve"
OPEN = (ReversalStage.WAITING, ReversalStage.SENT_BACK)


@dataclass(frozen=True)
class Target:
    """A posted paper: its store, its number, and the ledger entries to undo, newest first."""

    row: Any
    office: Office
    number: str
    transactions: list[InventoryTransaction]


def _of(document: Any) -> InventoryTransaction:
    return document.transaction


def _receipt(organization: Organization, pk: uuid.UUID) -> Target | None:
    row = (
        BrReceiptInfo.objects.select_for_update(of=("self",))
        .select_related("document__transaction", "office")
        .filter(organization=organization, document_id=pk, stage=ReceiptStage.POSTED)
        .first()
    )
    return Target(row, row.office, row.document.number, [_of(row.document)]) if row else None


def _receipt_undone(actor: User, target: Target) -> None:
    info = target.row
    if info.kind == ReceiptKind.AGAINST_PR:
        hooks.on_receipt_reversed(info, actor)
    info.stage, info.updated_by = ReceiptStage.REVERSED, actor
    info.save()


def _issue(organization: Organization, pk: uuid.UUID) -> Target | None:
    row = (
        BrIssueInfo.objects.select_for_update(of=("self",))
        .select_related("document__transaction", "office")
        .filter(organization=organization, document_id=pk, stage=IssueStage.POSTED)
        .first()
    )
    if row is None:
        return None
    back = live_returns(BrReturn.objects.filter(issue=row)).exists()
    if back or row.receipts.filter(stage=ReceiptStage.POSTED).exists():
        raise _came_back()
    return Target(row, row.office, row.challan_no, [_of(row.document)])


def _came_back() -> Exception:
    return _invalid(
        "paper",
        "Items already came back on this paper. Reverse those entries first.",
        "এই কাগজের মাল ইতিমধ্যে ফেরত এসেছে। আগে সেই এন্ট্রিগুলো রিভার্স করুন।",
        "came_back",
    )


def _requisition_issue(organization: Organization, pk: uuid.UUID) -> Target | None:
    row = (
        BrReqIssue.objects.select_for_update(of=("self",))
        .select_related("issue__transaction", "requisition__br_req__office")
        .filter(organization=organization, pk=pk, issue__reversed_at__isnull=True)
        .first()
    )
    if row is None:
        return None
    if live_returns(BrReturn.objects.filter(requisition=row.requisition)).exists():
        raise _came_back()
    return Target(row, row.requisition.br_req.office, row.challan_no, [row.issue.transaction])


def _damage(organization: Organization, pk: uuid.UUID) -> Target | None:
    row = (
        BrDamage.objects.select_for_update(of=("self",))
        .select_related("document__transaction", "writeoff__transaction", "office")
        .filter(organization=organization, document_id=pk, stage=DamageStage.WRITTEN_OFF)
        .first()
    )
    if row is None or row.writeoff is None:
        return None
    # out of the write-off first, then out of the block: the stock can be issued again
    return Target(row, row.office, row.writeoff.number, [_of(row.writeoff), _of(row.document)])


def _move(organization: Organization, pk: uuid.UUID) -> Target | None:
    row = (
        PoolTransfer.objects.select_for_update(of=("self",))
        .select_related("document__transaction", "office")
        .filter(organization=organization, document_id=pk, stage=MoveStage.POSTED)
        .first()
    )
    return Target(row, row.office, row.challan_no, [_of(row.document)]) if row else None


def _count(organization: Organization, pk: uuid.UUID) -> Target | None:
    row = (
        AuditSheet.objects.select_for_update(of=("self",))
        .select_related("adjustment__transaction", "office")
        .filter(organization=organization, pk=pk, stage=AuditStage.POSTED, adjustment__isnull=False)
        .first()
    )
    return Target(row, row.office, row.ref_no, [_of(row.adjustment)]) if row else None


def _return(organization: Organization, pk: uuid.UUID) -> Target | None:
    row = (
        standing(BrReturn.objects.filter(organization=organization, pk=pk))
        .select_for_update(of=("self",))
        .select_related("document__transaction", "office")
        .first()
    )
    if row is None:
        return None
    return Target(row, row.office, row.document.number, [_of(row.document)])


def _staged(stage: str) -> Callable[[User, Target], None]:
    def done(actor: User, target: Target) -> None:
        target.row.stage, target.row.updated_by = stage, actor
        target.row.save()

    return done


def _nothing_more(actor: User, target: Target) -> None:
    """The ledger entry itself says it was reversed."""


type Finder = Callable[[Organization, uuid.UUID], Target | None]
KINDS: dict[str, tuple[Finder, Callable[[User, Target], None]]] = {
    "stock_in": (_receipt, _receipt_undone),
    "direct_out": (_issue, _staged(IssueStage.REVERSED)),
    "requisition_issue": (_requisition_issue, _nothing_more),
    "return": (_return, _nothing_more),
    "damage": (_damage, _staged(DamageStage.REVERSED)),
    "category_move": (_move, _staged(MoveStage.REVERSED)),
    "count": (_count, _staged(AuditStage.REVERSED)),
}


def _record(actor: User | None, action: str, row: ReversalRequest, **after: Any) -> None:
    audit.record(
        actor, f"br_store.reversal.{action}", row, {"after": after} if after else {}, organization=row.organization
    )


def _reason(raw: str) -> str:
    reason = raw.strip()
    if not reason:
        raise _invalid("reason", "Say why it is reversed.", "রিভার্স করার কারণ লিখুন।", "required")
    return reason[:300]


def _target(organization: Organization, kind: str, paper_id: uuid.UUID) -> Target:
    if kind not in KINDS:
        raise _invalid(
            "kind", "This paper cannot be reversed here.", "এই কাগজ এখান থেকে রিভার্স করা যায় না।", "unknown_kind"
        )
    found = KINDS[kind][0](organization, paper_id)
    if found is None or any(t is None or t.state != TransactionState.POSTED for t in found.transactions):
        raise NotFoundError()
    return found


# ---------------------------------------------------------------- the store asks
def _writers(row: ReversalRequest) -> frozenset[uuid.UUID]:
    return rulebook.writers(row.created_by_id, row.updated_by_id)


def _send(actor: User, row: ReversalRequest) -> ReversalRequest:
    rulebook.ask(actor, row.organization, "reversal", row.office, row.pk, written_by=_writers(row))
    return row


@transaction.atomic
def ask(
    actor: User, organization: Organization, offices: Any, kind: str, paper_id: uuid.UUID, reason: str
) -> ReversalRequest:
    """Ask for the reversal of a posted paper of one of `offices` (the stores the person works in). One open request
    per paper."""
    text = _reason(reason)
    target = _target(organization, kind, paper_id)
    if not offices.filter(pk=target.office.pk).exists():
        raise NotFoundError()
    try:
        with transaction.atomic():
            row = ReversalRequest.objects.create(
                organization=organization, office=target.office, kind=kind, paper_id=paper_id, number=target.number,
                transaction=target.transactions[0], reason=text, created_by=actor, updated_by=actor,
            )  # fmt: skip
    except IntegrityError:
        raise _invalid(
            "paper", "A reversal of this paper was already asked for.", "এই কাগজের রিভার্সাল আগেই চাওয়া হয়েছে।", "open_exists"
        ) from None  # fmt: skip
    _record(actor, "asked", row, kind=kind, number=target.number, reason=text)
    return _send(actor, row)


def _row(organization: Organization, pk: uuid.UUID) -> ReversalRequest:
    row = (
        ReversalRequest.objects.select_for_update(of=("self",))
        .select_related("organization", "office", "transaction")
        .filter(organization=organization, pk=pk)
        .first()
    )
    if row is None:
        raise NotFoundError()
    return row


def _only_the_writer(actor: User, row: ReversalRequest) -> None:
    if row.created_by_id != actor.pk and not actor.is_super_admin:
        raise PermissionDeniedError()


@transaction.atomic
def send_again(actor: User, organization: Organization, pk: uuid.UUID, reason: str) -> ReversalRequest:
    """The writer corrects the reason of a request that was sent back."""
    row = _row(organization, pk)
    _only_the_writer(actor, row)
    if row.stage != ReversalStage.SENT_BACK:
        raise InvalidState()
    row.reason, row.stage, row.note, row.updated_by = _reason(reason), ReversalStage.WAITING, "", actor
    row.save()
    _record(actor, "corrected", row, reason=row.reason)
    return _send(actor, row)


@transaction.atomic
def cancel(actor: User, organization: Organization, pk: uuid.UUID) -> ReversalRequest:
    row = _row(organization, pk)
    _only_the_writer(actor, row)
    if row.stage not in OPEN:
        raise InvalidState()
    engine.withdraw(actor, organization, APPROVAL_TYPE, pk)
    row.stage, row.updated_by = ReversalStage.CANCELLED, actor
    row.save()
    _record(actor, "cancelled", row)
    return row


# ---------------------------------------------------------------- the answers
def _on_approved(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    row = _row(organization, pk)
    if row.stage != ReversalStage.WAITING:
        return
    target = _target(organization, row.kind, row.paper_id)
    owner = rulebook.posts_as(row.created_by, row.office, ASK)
    made = [posting.reverse_transaction(t, owner, row.reason).transaction for t in target.transactions]
    KINDS[row.kind][1](actor, target)
    services_memo.cancel(actor, row.kind, row.paper_id, f"{selectors_memo.REVERSED}: {row.reason}")
    row.reversal, row.stage, row.note, row.updated_by = made[0], ReversalStage.DONE, comment[:500], actor
    row.save()
    _record(actor, "done", row, reversal=made[0].number, approver=str(actor.pk))


def _answered(stage: str, action: str) -> Any:
    def done(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
        row = _row(organization, pk)
        if row.stage != ReversalStage.WAITING:
            return
        row.stage, row.note, row.updated_by = stage, comment[:500], actor
        row.save()
        _record(actor, action, row, comment=comment)

    return done


def _load(organization: Organization, pk: uuid.UUID) -> workflow_registry.DocumentInfo | None:
    row = (
        ReversalRequest.objects.select_for_update(of=("self",))
        .select_related("office")
        .filter(organization=organization, pk=pk)
        .first()
    )
    if row is None:
        return None
    return workflow_registry.DocumentInfo(
        number=row.number, title=f"Reversal {row.office.display_code} {row.number}", version=1,
        open_for_approval=row.stage == ReversalStage.WAITING, warehouse_id=row.office.warehouse_id,  # type: ignore[arg-type]
        requester_id=row.created_by_id, authors=_writers(row),
    )  # fmt: skip


def register() -> None:
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=APPROVAL_TYPE, name_en="Reversal", name_bn="রিভার্সাল", approve_permission=APPROVE, submit_permission=ASK,
            load=_load, on_approved=_on_approved, on_rejected=_answered(ReversalStage.REJECTED, "rejected"),
            on_returned=_answered(ReversalStage.SENT_BACK, "sent_back"), link=lambda pk: f"/br/approvals?id={pk}",
            announces_outcome=False,
        )
    )  # fmt: skip
