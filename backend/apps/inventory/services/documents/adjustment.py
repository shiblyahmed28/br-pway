"""Adjustments (6.3, CONCEPT §50): stock found or missing, always with a reason, each line into or out of stock.

With `inventory.adjustment_approval` on, whoever posts is not whoever wrote the draft: the posting is the approval.
FUTURE(9.1): the approval engine replaces this one step. FUTURE(12.2): audit variances post AUDIT_ADJUSTMENT."""

from __future__ import annotations

from functools import partial

from core.accounts.models import User
from core.audit import selectors as audit_selectors
from core.common.exceptions import UnprocessableError
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from ...models import (
    DocumentKind,
    InventoryStatus,
    LineDirection,
    StockDocument,
    StockDocumentLine,
    TransactionType,
)
from ..posting import PostingLine
from . import drafts, stock_in, stock_out

APPROVAL_SETTING = "inventory.adjustment_approval"


def _line_rule(line: drafts.DocumentLine, statuses: drafts.Statuses, number: int) -> tuple[str, InventoryStatus, None]:
    if line.direction not in (LineDirection.IN, LineDirection.OUT):
        raise drafts.invalid(
            f"lines[{number}].direction", "Say whether it adds or removes.", "যোগ না বাদ তা বলুন।", "required"
        )
    return line.direction, statuses.get(line.status_id, "AVAILABLE"), None


def _posting_line(
    actor: User, organization: Organization, document: StockDocument, number: int, line: StockDocumentLine
) -> PostingLine:
    build = stock_in.posting_line_in if line.direction == LineDirection.IN else stock_out.posting_line_out
    return build(actor, organization, document, number, line)


def _check_second_person(actor: User, organization: Organization, document: StockDocument) -> None:
    if not settings_selectors.get(APPROVAL_SETTING, org=organization, warehouse=document.warehouse_id):
        return
    # anyone who ever wrote it, not only the last one: a remark must not wash out the quantities someone typed
    wrote = audit_selectors.audit_logs(organization).filter(
        object_id=document.pk,
        actor_id=actor.pk,
        action__in=("inventory.adjustment.created", "inventory.adjustment.updated"),
    )
    if actor.pk in (document.created_by_id, document.updated_by_id) or wrote.exists():
        message = "Another person with the adjustment permission has to post this."
        raise UnprocessableError(
            message,
            message_bn="সমন্বয়ের অনুমতি আছে এমন অন্য একজনকে এটি পোস্ট করতে হবে।",
            code="second_person_required",
        )


KIND = drafts.Kind(
    code=DocumentKind.ADJUSTMENT,
    permission="inventory.adjustment.post",
    txn_type=TransactionType.ADJUSTMENT,
    source_doc_type="inventory.adjustment",
    event="inventory.adjusted",
    receiver_required=False,
    reason_required=True,
    line_rule=_line_rule,
    posting_line=_posting_line,
    check_post=_check_second_person,
)

create = partial(drafts.create, KIND)
update = partial(drafts.update, KIND)
cancel = partial(drafts.cancel, KIND)
post = partial(drafts.post, KIND)
