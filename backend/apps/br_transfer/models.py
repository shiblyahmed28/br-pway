"""br_transfer: store-to-store transfer (docs/modules/br_transfer.md, docs/DATABASE.md §br_transfer).

The stock itself moves in a core `inventory.StockTransfer` (one per order, one line per place it is taken from).
These tables hold what BR adds: who asked, who ordered and why, the items of the order, the carrier, whose code let it
go, the gate pass, inspection and what was short or damaged."""

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q

from core.common.models import BaseModel, OrgOwnedModel


class RequestStatus(models.TextChoices):
    OPEN = "OPEN", "Open"
    PARTLY_ORDERED = "PARTLY_ORDERED", "Partly ordered"
    ORDERED = "ORDERED", "Ordered"
    CLOSED = "CLOSED", "Closed"
    REJECTED = "REJECTED", "Rejected"


class TransferRequest(BaseModel, OrgOwnedModel):
    """A store (`office`) that lacks material asks its AEN/SAEN for it."""

    no = models.CharField(max_length=40)  # TRQ/…
    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")  # the store that needs it
    status = models.CharField(max_length=16, choices=RequestStatus.choices, default=RequestStatus.OPEN)
    reason = models.CharField(max_length=300)
    needed_by = models.DateField(null=True, blank=True)
    requisition_ref = models.CharField(max_length=60, blank=True, default="")
    note = models.CharField(max_length=500, blank=True, default="")  # the rejection reason
    # an office above the store that was asked as well: the DEN, the CE, or the CE of the other zone
    passed_to = models.ForeignKey("br_org.Office", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    passed_by = models.JSONField(default=list, blank=True)  # who passed it on, as printed in the challan remarks

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "no"], name="uniq_br_transfer_request_no")]
        indexes = [models.Index(fields=["office", "status"], name="br_trq_office_status_idx")]


class TransferRequestLine(BaseModel, OrgOwnedModel):
    request = models.ForeignKey(TransferRequest, on_delete=models.CASCADE, related_name="lines")
    item = models.ForeignKey("masterdata.Item", on_delete=models.PROTECT, related_name="+")
    pool = models.ForeignKey("inventory.StockPool", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    grade = models.ForeignKey("inventory.StockGrade", on_delete=models.PROTECT, related_name="+")
    qty_needed = models.DecimalField(max_digits=14, decimal_places=3)
    qty_ordered = models.DecimalField(max_digits=14, decimal_places=3, default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(qty_needed__gt=0), name="br_trq_line_qty_positive"),
            models.CheckConstraint(condition=Q(qty_ordered__gte=0), name="br_trq_line_ordered_not_negative"),
        ]


class TransferStage(models.TextChoices):
    ORDERED = "ORDERED", "Ordered"
    WAITING_DISPATCH = "WAITING_DISPATCH", "Waiting for the Store In-Charge to release it"  # only papers before 13.6
    READY = "READY", "Ready, waiting for the code of the SSAE"
    IN_TRANSIT = "IN_TRANSIT", "On the road"
    INSPECTION = "INSPECTION", "Being inspected"
    RECEIVED = "RECEIVED", "Received"
    SHORTAGE = "SHORTAGE", "Received, a difference waits for the AEN/SAEN"
    RETURNED = "RETURNED", "Refused at inspection and sent back to the source"
    CLOSED = "CLOSED", "Closed"
    CANCELLED = "CANCELLED", "Cancelled"


class TransferOrderInfo(BaseModel, OrgOwnedModel):
    """What BR knows about one core transfer document."""

    transfer = models.OneToOneField("inventory.StockTransfer", on_delete=models.PROTECT, related_name="br_order")
    request = models.ForeignKey(TransferRequest, null=True, blank=True, on_delete=models.PROTECT, related_name="orders")
    source = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    destination = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    stage = models.CharField(max_length=16, choices=TransferStage.choices, default=TransferStage.ORDERED)
    ordered_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    ordered_by_role = models.CharField(max_length=40)  # the post that ordered, e.g. AEN, DEN
    resolver_office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    order_text_bn = models.TextField(blank=True, default="")
    officers_bn = models.CharField(max_length=500, blank=True, default="")  # who ordered it, for the challan remarks
    carrier = models.ForeignKey("br_org.Employee", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    inspection_required = models.BooleanField(default=False)
    order_no = models.CharField(max_length=40, blank=True, default="", db_default="")  # the memo number of the order
    gate_pass_no = models.CharField(max_length=40, blank=True, default="")
    challan_no = models.CharField(max_length=40, blank=True, default="")
    prepared_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    otp_challenges = models.JSONField(default=dict, blank=True)  # what was asked, see br_store/services_code.py
    confirmed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    confirmed_at = models.DateTimeField(null=True, blank=True)
    closed_by_paper = models.BooleanField(default=False)  # not live: the signed challan closed it
    note = models.CharField(max_length=500, blank=True, default="")
    dispatched_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~Q(source=models.F("destination")), name="br_transfer_order_two_offices"),
        ]
        indexes = [
            models.Index(fields=["source", "stage"], name="br_tord_source_stage_idx"),
            models.Index(fields=["destination", "stage"], name="br_tord_dest_stage_idx"),
        ]


class TransferOrderLine(BaseModel, OrgOwnedModel):
    """One item of an order: what was ordered, and what became of it on arrival."""

    order = models.ForeignKey(TransferOrderInfo, on_delete=models.CASCADE, related_name="lines")
    line_no = models.PositiveSmallIntegerField()
    request_line = models.ForeignKey(
        TransferRequestLine, null=True, blank=True, on_delete=models.PROTECT, related_name="order_lines"
    )
    item = models.ForeignKey("masterdata.Item", on_delete=models.PROTECT, related_name="+")
    pool = models.ForeignKey("inventory.StockPool", on_delete=models.PROTECT, related_name="+")
    grade = models.ForeignKey("inventory.StockGrade", on_delete=models.PROTECT, related_name="+")
    qty = models.DecimalField(max_digits=14, decimal_places=3)  # ordered = to be dispatched
    accepted_qty = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)  # by the inspection
    qty_received = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)  # good, usable at once
    qty_damaged = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    qty_short = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    qty_returned = models.DecimalField(max_digits=14, decimal_places=3, default=0)  # refused at inspection, sent back
    reason = models.CharField(max_length=300, blank=True, default="")  # why some of it is short or damaged

    class Meta:
        ordering = ["line_no"]
        constraints = [
            models.UniqueConstraint(fields=["order", "line_no"], name="uniq_br_transfer_order_line"),
            models.CheckConstraint(condition=Q(qty__gt=0), name="br_tord_line_qty_positive"),
            models.CheckConstraint(
                condition=Q(qty_short__gte=0, qty_damaged__gte=0, qty_returned__gte=0),
                name="br_tord_line_not_negative",
            ),
        ]


class InspectionResult(models.TextChoices):
    OK = "OK", "Accepted"
    PARTIAL = "PARTIAL", "Partly accepted"
    REJECTED = "REJECTED", "Rejected"


class InspectionStatus(models.TextChoices):
    ASSIGNED = "ASSIGNED", "Team assigned"
    SUBMITTED = "SUBMITTED", "Report submitted"
    APPROVED = "APPROVED", "Report approved"


class TransferInspection(BaseModel, OrgOwnedModel):
    order = models.OneToOneField(TransferOrderInfo, on_delete=models.PROTECT, related_name="inspection")
    team = ArrayField(models.UUIDField(), default=list)  # employee ids
    status = models.CharField(max_length=10, choices=InspectionStatus.choices, default=InspectionStatus.ASSIGNED)
    result = models.CharField(max_length=10, choices=InspectionResult.choices, blank=True, default="")
    report_bn = models.TextField(blank=True, default="")
    reported_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    approved_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
