"""br_purchase: purchase requisition (docs/modules/br_purchase.md, docs/DATABASE.md §br_purchase).

No core stock document: a PR asks for items to be bought, goes up the approval chain and then waits for supply. The
stock itself arrives through the stock-in "against PR" (4.4), which reports each posted receipt to `ReceiptLink`."""

from django.db import models
from django.db.models import Q

from core.common.models import BaseModel, OrgOwnedModel


class PrStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    IN_APPROVAL = "IN_APPROVAL", "In approval"
    APPROVED_AWAITING_SUPPLY = "APPROVED_AWAITING_SUPPLY", "Approved, awaiting supply"
    PARTLY_RECEIVED = "PARTLY_RECEIVED", "Partly received"
    CLOSED = "CLOSED", "Closed"
    REJECTED = "REJECTED", "Rejected"
    CANCELLED = "CANCELLED", "Cancelled"


OPEN_FOR_SUPPLY = (PrStatus.APPROVED_AWAITING_SUPPLY, PrStatus.PARTLY_RECEIVED)


class PurchaseRequisition(BaseModel, OrgOwnedModel):
    no = models.CharField(max_length=40)  # PR/…
    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=30, choices=PrStatus.choices, default=PrStatus.DRAFT)
    justification = models.CharField(max_length=500)
    est_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    closed_reason = models.CharField(max_length=300, blank=True, default="")  # DEN's words on an early close / cancel
    closed_at = models.DateTimeField(null=True, blank=True)  # when all was received, or it was stopped or refused
    note = models.CharField(max_length=500, blank=True, default="")  # the approver's words on a send back or rejection

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "no"], name="uniq_br_pr_no")]
        indexes = [models.Index(fields=["office", "status"], name="br_pr_office_status_idx")]


class PrLine(BaseModel, OrgOwnedModel):
    pr = models.ForeignKey(PurchaseRequisition, on_delete=models.CASCADE, related_name="lines")
    line_no = models.PositiveIntegerField()
    item = models.ForeignKey("masterdata.Item", on_delete=models.PROTECT, related_name="+")
    pool = models.ForeignKey("inventory.StockPool", on_delete=models.PROTECT, related_name="+")
    qty = models.DecimalField(max_digits=14, decimal_places=3)  # asked
    approved_qty = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)  # the receipt ceiling
    est_rate = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    qty_received = models.DecimalField(max_digits=14, decimal_places=3, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["pr", "line_no"], name="uniq_br_prline_no"),
            models.UniqueConstraint(fields=["pr", "item", "pool"], name="uniq_br_prline_item_pool"),
            models.CheckConstraint(condition=Q(qty__gt=0), name="br_prline_qty_positive"),
            models.CheckConstraint(
                condition=Q(approved_qty__isnull=True) | Q(approved_qty__gte=0), name="br_prline_approved_not_negative"
            ),
            models.CheckConstraint(condition=Q(qty_received__gte=0), name="br_prline_received_not_negative"),
        ]


class ReceiptLink(BaseModel, OrgOwnedModel):
    """One posted stock-in that brought part of a PR line."""

    pr_line = models.ForeignKey(PrLine, on_delete=models.PROTECT, related_name="receipts")
    receipt = models.ForeignKey("br_store.BrReceiptInfo", on_delete=models.PROTECT, related_name="+")
    qty = models.DecimalField(max_digits=14, decimal_places=3)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["pr_line", "receipt"], name="uniq_br_receiptlink"),
            models.CheckConstraint(condition=Q(qty__gt=0), name="br_receiptlink_qty_positive"),
        ]
