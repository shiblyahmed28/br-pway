"""br_store: store settings tables (docs/DATABASE.md §br_store). Later prompts add the stock-flow tables here."""

from typing import Any

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.common.models import BaseModel, OrgOwnedModel


class OfficeEnforcement(BaseModel, OrgOwnedModel):
    """Not used since 11.3: a store's own answer is a value of the setting itself (`core.settings_registry`), and
    migration 0014 copied every row there. The table stays, with its rows (D-BR-120).
    Before: one office's answer for one transaction type. A null column meant "use the general rule".
    `txn_type` is a transaction type of `br_store.policy.TXN_TYPES` or `transfer_receive` (inspection only)."""

    office = models.ForeignKey("br_org.Office", on_delete=models.CASCADE, related_name="enforcement")
    txn_type = models.CharField(max_length=30)
    incharge_required = models.BooleanField(null=True, blank=True)
    inspection_required = models.BooleanField(null=True, blank=True)
    reason = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["office", "txn_type"], name="uniq_br_enforcement_office_txn"),
            models.CheckConstraint(
                condition=Q(incharge_required__isnull=False) | Q(inspection_required__isnull=False),
                name="br_enforcement_has_an_answer",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.office_id} {self.txn_type}"


class IssueLimit(BaseModel, OrgOwnedModel):
    """Not used since 13.2: migration 0017 copied every quantity limit to `PostLimit`. The table stays, with its rows
    (D-BR-129). Before: what one store may issue without going up the chain: per item or per pool (exactly one), per
    issue and per month, by quantity and/or value. A blank measure is not limited. `tiers` say who must approve above
    the limit:
    `[{"over_factor": 1, "resolver": "sub_division"}, {"over_factor": 3, "resolver": "division"}]`."""

    office = models.ForeignKey("br_org.Office", on_delete=models.CASCADE, related_name="issue_limits")
    item = models.ForeignKey("masterdata.Item", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    pool = models.ForeignKey("inventory.StockPool", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    per_issue_qty = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    per_issue_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    per_month_qty = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    per_month_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    tiers = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(item__isnull=False) & Q(pool__isnull=True))
                | (Q(item__isnull=True) & Q(pool__isnull=False)),
                name="br_limit_item_xor_pool",
            ),
            models.UniqueConstraint(
                fields=["office", "item"], condition=Q(item__isnull=False, is_active=True), name="uniq_br_limit_item"
            ),
            models.UniqueConstraint(
                fields=["office", "pool"], condition=Q(pool__isnull=False, is_active=True), name="uniq_br_limit_pool"
            ),
        ]

    def __str__(self) -> str:
        return f"limit {self.office_id} {self.item_id or self.pool_id}"


class LimitPost(models.TextChoices):
    """The posts a limit can be set for. Everybody who is no mate, keyman or wayman, and office use, is OTHER."""

    MATE = "MATE", "Mate"
    KEYMAN = "KEYMAN", "Keyman"
    WAYMAN = "WAYMAN", "Wayman"
    OTHER = "OTHER", "Other"


class PostLimit(BaseModel, OrgOwnedModel):
    """How much a person may draw without the AEN/SAEN: for a post or for one person (exactly one), of an item or of a
    stock category (exactly one), per issue and per calendar month (at least one; a blank one limits nothing). `office`
    null: for every store. Which row counts for whom: `services_limits.check_lines`."""

    office = models.ForeignKey(
        "br_org.Office", null=True, blank=True, on_delete=models.CASCADE, related_name="post_limits"
    )
    post = models.CharField(max_length=10, choices=LimitPost.choices, blank=True, default="")
    employee = models.ForeignKey("br_org.Employee", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    item = models.ForeignKey("masterdata.Item", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    pool = models.ForeignKey("inventory.StockPool", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    per_issue = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    per_month = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(~Q(post="") & Q(employee__isnull=True)) | (Q(post="") & Q(employee__isnull=False)),
                name="br_postlimit_post_xor_person",
            ),
            models.CheckConstraint(
                condition=(Q(item__isnull=False) & Q(pool__isnull=True))
                | (Q(item__isnull=True) & Q(pool__isnull=False)),
                name="br_postlimit_item_xor_pool",
            ),
            models.CheckConstraint(  # a blank number passes a check, so each is compared only when it is there
                condition=(Q(per_issue__isnull=False) | Q(per_month__isnull=False))
                & (Q(per_issue__isnull=True) | Q(per_issue__gte=0))
                & (Q(per_month__isnull=True) | Q(per_month__gte=0)),
                name="br_postlimit_a_number",
            ),
            models.UniqueConstraint(
                fields=["organization", "office", "post", "employee", "item", "pool"],
                condition=Q(is_active=True),
                nulls_distinct=False,
                name="uniq_br_postlimit",
            ),
        ]

    def __str__(self) -> str:
        return f"limit {self.office_id or 'all'} {self.post or self.employee_id} {self.item_id or self.pool_id}"


class WorkType(BaseModel, OrgOwnedModel):
    """What the material is issued for (direct out, requisitions). An admin list; switched off, never deleted."""

    code = models.CharField(max_length=30)
    name_bn = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120, blank=True)
    sort = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "code"], name="uniq_br_worktype_code")]
        ordering = ["sort", "code"]

    def __str__(self) -> str:
        return self.code


class IssueStage(models.TextChoices):
    """Where a direct out is. The core document stays a DRAFT until it is posted or cancelled."""

    DRAFT = "DRAFT", "Draft"
    WAITING_INCHARGE = "WAITING_INCHARGE", "Waiting for the Store In-Charge"
    WAITING_TIER = "WAITING_TIER", "Waiting for the over-limit approvers"
    READY = "READY", "Ready: OTP and post"
    POSTED = "POSTED", "Posted"
    REJECTED = "REJECTED", "Rejected"
    CANCELLED = "CANCELLED", "Cancelled"
    REVERSED = "REVERSED", "Reversed"


class ReceiverKind(models.TextChoices):
    GANG_MEMBER = "GANG_MEMBER", "Gang member"
    EMPLOYEE = "EMPLOYEE", "Employee"
    OFFICE_USE = "OFFICE_USE", "Office use"


class RequestVia(models.TextChoices):
    PHONE = "PHONE", "Phone"
    IN_PERSON = "IN_PERSON", "In person"
    APP = "APP", "App"


class BrIssueInfo(BaseModel, OrgOwnedModel):
    """The BR side of a core stock-out document (one to one): who receives, what for, where the approval is, and the
    challan number once posted. `split_parent` is set on the child document that holds the over-limit lines."""

    document = models.OneToOneField("inventory.StockDocument", on_delete=models.PROTECT, related_name="br_issue")
    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    stage = models.CharField(max_length=20, choices=IssueStage.choices, default=IssueStage.DRAFT)
    receiver_kind = models.CharField(max_length=12, choices=ReceiverKind.choices)
    employee = models.ForeignKey("br_org.Employee", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    gang = models.ForeignKey("br_org.Gang", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    request_via = models.CharField(max_length=10, choices=RequestVia.choices, default=RequestVia.PHONE)
    work_type = models.ForeignKey(WorkType, on_delete=models.PROTECT, related_name="+")
    line_side = ArrayField(models.CharField(max_length=4), default=list, blank=True)  # Up, Down, Yard
    real_date = models.DateField(default=timezone.localdate)  # the day the items left, not the day of the entry
    late_reason = models.CharField(max_length=300, blank=True, default="", db_default="")  # why it is entered so late
    km_from = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    km_to = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    work_desc_bn = models.TextField(blank=True)  # goes to "To what work issued" of the B.R.E/1730
    expects_recovery = models.BooleanField(default=False)
    expected_recovery_qty = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    challan_no = models.CharField(max_length=40, blank=True)
    challan_year = models.PositiveSmallIntegerField(default=0, db_default=0)  # of a memo number; 0: older numbers
    # the codes asked for: {"issuer": challenge id, "receiver": challenge id}
    otp_challenges = models.JSONField(default=dict, blank=True)
    split_parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    note = models.CharField(max_length=500, blank=True)  # the last send-back or rejection comment
    # recovered material (4.4): the SSAE may close the "recovery due" badge by hand; the reminder goes out once
    recovery_closed_at = models.DateTimeField(null=True, blank=True)
    recovery_closed_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    recovery_reminded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(receiver_kind="OFFICE_USE") | Q(employee__isnull=False), name="br_issue_receiver_named"
            ),
            models.CheckConstraint(
                condition=Q(km_from__isnull=True) | Q(km_to__isnull=True) | Q(km_from__lte=models.F("km_to")),
                name="br_issue_km_order",
            ),
            models.UniqueConstraint(
                fields=["organization", "challan_no", "challan_year"],
                condition=~Q(challan_no=""),
                name="uniq_br_issue_challan_year",
            ),
        ]
        indexes = [models.Index(fields=["office", "stage"], name="br_issue_office_stage_idx")]


class ReceiverParty(BaseModel, OrgOwnedModel):
    """The core party that stands for a BR employee or gang as the receiver of stock (core parties cannot link BR
    employees). Made on first use."""

    employee = models.OneToOneField(
        "br_org.Employee", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    gang = models.OneToOneField("br_org.Gang", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    party = models.ForeignKey("masterdata.Party", on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(employee__isnull=False) & Q(gang__isnull=True))
                | (Q(employee__isnull=True) & Q(gang__isnull=False)),
                name="br_receiver_party_one",
            ),
        ]


class SourceKind(models.TextChoices):
    PROJECT = "PROJECT", "Project"
    CONTRACT = "CONTRACT", "Contract"
    SECTION_REHAB = "SECTION_REHAB", "Section rehabilitation"
    OTHER = "OTHER", "Other"


class SourceBatch(BaseModel, OrgOwnedModel):
    """Where a lot of material came from (a project, a contract, a rehabilitated section), so S A Return stock keeps
    its source."""

    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=14, choices=SourceKind.choices)
    title_bn = models.CharField(max_length=200)
    reference_no = models.CharField(max_length=80, blank=True)
    date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)  # off: finished, no longer offered for a new receipt

    class Meta:
        ordering = ["-date", "title_bn"]
        indexes = [models.Index(fields=["office", "kind"], name="br_srcbatch_office_idx")]


class ReceiptKind(models.TextChoices):
    AGAINST_PR = "AGAINST_PR", "Against a purchase requisition"
    PROJECT = "PROJECT", "From a project"
    CONTRACT = "CONTRACT", "From a contract"
    SECTION_REHAB = "SECTION_REHAB", "From section rehabilitation"
    RECOVERED = "RECOVERED", "Recovered after work"
    DIRECT = "DIRECT", "Direct stock in"


class ReceiptStage(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    WAITING_INCHARGE = "WAITING_INCHARGE", "Waiting for approval"  # SSAE or AEN/SAEN: the approval knows the step
    POSTED = "POSTED", "Posted"
    REJECTED = "REJECTED", "Rejected"
    CANCELLED = "CANCELLED", "Cancelled"
    REVERSED = "REVERSED", "Reversed"


class BrReceiptInfo(BaseModel, OrgOwnedModel):
    """The BR side of a core stock-in document (one to one): the variant, where it came from and where it is."""

    document = models.OneToOneField("inventory.StockDocument", on_delete=models.PROTECT, related_name="br_receipt")
    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=14, choices=ReceiptKind.choices)
    stage = models.CharField(max_length=20, choices=ReceiptStage.choices, default=ReceiptStage.DRAFT)
    source_batch = models.ForeignKey(SourceBatch, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    pr_ref = models.CharField(
        max_length=60, blank=True
    )  # AGAINST_PR: the purchase requisition number (lines come with 5.3)
    issue = models.ForeignKey(BrIssueInfo, null=True, blank=True, on_delete=models.PROTECT, related_name="receipts")
    received_on = models.DateField()  # the real date
    late_reason = models.CharField(max_length=300, blank=True, default="", db_default="")  # why it is entered so late
    from_whom = models.CharField(max_length=200, blank=True)
    voucher_no = models.CharField(max_length=80, blank=True)  # contract / voucher / challan number of the papers
    note = models.CharField(max_length=500, blank=True)

    class Meta:
        indexes = [models.Index(fields=["office", "stage"], name="br_receipt_office_stage_idx")]
        constraints = [
            models.CheckConstraint(
                condition=~Q(kind="RECOVERED") | Q(issue__isnull=False), name="br_receipt_recovered_has_issue"
            ),
        ]


class RecoveryLink(BaseModel, OrgOwnedModel):
    """Recovered material received against an issue: how much came back (sum of the receipt's lines)."""

    issue = models.ForeignKey(BrIssueInfo, on_delete=models.PROTECT, related_name="recoveries")
    receipt = models.OneToOneField(BrReceiptInfo, on_delete=models.PROTECT, related_name="recovery")
    qty = models.DecimalField(max_digits=14, decimal_places=3)


class ReqVia(models.TextChoices):
    APP = "APP", "Mobile app"
    OFFICE = "OFFICE", "Entered at the office"


class BrReqInfo(BaseModel, OrgOwnedModel):
    """What BR adds to a core requisition (one to one): who asked from where, for what work, and who collects."""

    requisition = models.OneToOneField("workflow.Requisition", on_delete=models.PROTECT, related_name="br_req")
    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    via = models.CharField(max_length=6, choices=ReqVia.choices, default=ReqVia.APP)
    requester_employee = models.ForeignKey(
        "br_org.Employee", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )  # who asked, when the keeper entered it for them (via OFFICE)
    gang = models.ForeignKey("br_org.Gang", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    work_type = models.ForeignKey(WorkType, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    line_side = ArrayField(models.CharField(max_length=4), default=list, blank=True)
    km_from = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    km_to = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    work_desc_bn = models.TextField(blank=True)
    collector = models.ForeignKey("br_org.Employee", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    forwarded_at = models.DateTimeField(null=True, blank=True)
    client_key = models.CharField(max_length=40, blank=True, default="")  # one per press of Send
    resend_key = models.CharField(max_length=40, blank=True, default="")  # the same, for the last corrected send
    # 13.4: the lines within their limit went on by themselves; this one was split off that one
    split_from = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="split_into")
    # what the keeper has put ready and the stock out has not taken yet: line number -> quantity in the base unit
    ready_at = models.DateTimeField(null=True, blank=True)
    ready_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    ready_qty = models.JSONField(default=dict, blank=True)
    otp_challenges = models.JSONField(default=dict, blank=True)  # see `services_code`

    class Meta:
        indexes = [models.Index(fields=["office"], name="br_reqinfo_office_idx")]
        constraints = [
            models.UniqueConstraint(
                fields=["created_by", "client_key"], condition=~Q(client_key=""), name="br_reqinfo_client_key_uniq"
            ),
            models.CheckConstraint(
                condition=Q(km_from__isnull=True) | Q(km_to__isnull=True) | Q(km_from__lte=models.F("km_to")),
                name="br_reqinfo_km_order",
            ),
        ]


class BrReqIssue(BaseModel, OrgOwnedModel):
    """One stock out against a requisition: its challan number, when the requester was told it is ready, when it left
    and whose code let it go. Before 13.4 the stock left first and a code of the collector followed: such a row may have
    no `collected_at`, and `otp_challenge` and `otp_for` are of those days only."""

    issue = models.OneToOneField("workflow.RequisitionIssue", on_delete=models.PROTECT, related_name="br_issue")
    requisition = models.ForeignKey("workflow.Requisition", on_delete=models.PROTECT, related_name="+")
    challan_no = models.CharField(max_length=60)
    challan_year = models.PositiveSmallIntegerField(default=0, db_default=0)  # of a memo number; 0: older numbers
    ready_at = models.DateTimeField(null=True, blank=True)
    collected_at = models.DateTimeField(null=True, blank=True)
    otp_challenge = models.CharField(max_length=64, blank=True)
    otp_for = models.ForeignKey("br_org.Employee", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    confirmed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    confirmed_at = models.DateTimeField(null=True, blank=True)  # when the In-Charge's code was right

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "challan_no", "challan_year"], name="br_reqissue_challan_year_uniq"
            )
        ]


class ReturnStage(models.TextChoices):
    WAITING = "WAITING", "Waiting for approval"
    SENT_BACK = "SENT_BACK", "Sent back for correction"
    POSTED = "POSTED", "Taken into stock"
    REJECTED = "REJECTED", "Rejected"
    CANCELLED = "CANCELLED", "Cancelled"


class BrReturn(BaseModel, OrgOwnedModel):
    """Unused items that come back (13.7): asked on the phone by who has them, or written by the store. The In-Charge
    answers; `document` is the core return that then took them into stock, in the category and condition in which they
    were handed out (`parts`: `[{pool, grade, qty}]`, base unit)."""

    document = models.OneToOneField(
        "inventory.StockDocument", null=True, blank=True, on_delete=models.PROTECT, related_name="br_return"
    )
    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    # either a requisition line, or (D-BR-054) an item of a direct stock out (`issue` and `item`)
    requisition = models.ForeignKey(
        "workflow.Requisition", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    line = models.ForeignKey(
        "workflow.RequisitionLine", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    issue = models.ForeignKey(
        "BrIssueInfo", null=True, blank=True, on_delete=models.PROTECT, related_name="returns_back"
    )
    item = models.ForeignKey("masterdata.Item", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    qty = models.DecimalField(max_digits=14, decimal_places=3)
    parts = models.JSONField(default=list)
    reason = models.CharField(max_length=300, blank=True)
    stage = models.CharField(max_length=10, choices=ReturnStage.choices, default=ReturnStage.WAITING)
    note = models.CharField(max_length=500, blank=True)  # the approver's words
    client_key = models.CharField(max_length=40, blank=True, default="")  # one per press of Send on the phone

    class Meta:
        indexes = [models.Index(fields=["office", "stage"], name="br_return_office_stage_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(qty__gt=0), name="br_return_qty_gt_0"),
            models.CheckConstraint(
                condition=(Q(line__isnull=False, requisition__isnull=False, issue__isnull=True))
                | (Q(line__isnull=True, requisition__isnull=True, issue__isnull=False, item__isnull=False)),
                name="br_return_one_source",
            ),
            models.CheckConstraint(
                condition=~Q(stage="POSTED") | Q(document__isnull=False), name="br_return_posted_has_document"
            ),
            models.UniqueConstraint(
                fields=["created_by", "client_key"], condition=~Q(client_key=""), name="br_return_key_uniq"
            ),
        ]

    @property
    def what(self) -> Any:
        """The item, wherever it is named."""
        return self.line.item if self.line is not None else self.item

    @property
    def number(self) -> str:
        """The paper the items left on."""
        if self.requisition is not None:
            return str(self.requisition.number)
        return self.issue.challan_no if self.issue is not None else ""


class DamageStage(models.TextChoices):
    WAITING = "WAITING", "Waiting for approval"
    SENT_BACK = "SENT_BACK", "Sent back for correction"  # the stock stays blocked
    WRITTEN_OFF = "WRITTEN_OFF", "Written off"
    REJECTED = "REJECTED", "Rejected, stock released"
    CANCELLED = "CANCELLED", "Cancelled, stock released"
    REVERSED = "REVERSED", "Reversed"


class BrDamage(BaseModel, OrgOwnedModel):
    """A damage / unserviceable report. `document` is the core status change that blocked the stock (AVAILABLE to
    DAMAGED); approval posts `writeoff` (a core adjustment out of DAMAGED), rejection releases the stock again."""

    document = models.OneToOneField("inventory.StockDocument", on_delete=models.PROTECT, related_name="br_damage")
    writeoff = models.OneToOneField(
        "inventory.StockDocument", null=True, blank=True, on_delete=models.PROTECT, related_name="br_damage_writeoff"
    )
    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    stage = models.CharField(max_length=12, choices=DamageStage.choices, default=DamageStage.WAITING)
    reason_bn = models.CharField(max_length=300)
    note = models.CharField(max_length=500, blank=True)  # the approver's comment on a rejection

    class Meta:
        indexes = [models.Index(fields=["office", "stage"], name="br_damage_office_stage_idx")]


class MoveStage(models.TextChoices):
    WAITING_INCHARGE = "WAITING_INCHARGE", "Waiting for approval"  # the approval knows whose step it is
    SENT_BACK = "SENT_BACK", "Sent back for correction"  # the stock stays held
    POSTED = "POSTED", "Posted"
    REJECTED = "REJECTED", "Rejected"
    CANCELLED = "CANCELLED", "Cancelled"
    REVERSED = "REVERSED", "Reversed"


class PoolTransfer(BaseModel, OrgOwnedModel):
    """Stock moved between pools of one store (core POOL_MOVE document), with its own challan number."""

    document = models.OneToOneField("inventory.StockDocument", on_delete=models.PROTECT, related_name="br_pool_move")
    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    stage = models.CharField(max_length=18, choices=MoveStage.choices)
    challan_no = models.CharField(max_length=60, blank=True)
    reason_bn = models.CharField(max_length=300)
    note = models.CharField(max_length=500, blank=True)

    class Meta:
        indexes = [models.Index(fields=["office", "stage"], name="br_pmove_office_stage_idx")]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "challan_no"], condition=~Q(challan_no=""), name="br_pmove_challan_uniq"
            )
        ]


class AuditStage(models.TextChoices):
    COUNTING = "COUNTING", "Counting"
    WAITING = "WAITING", "Waiting for approval"
    SENT_BACK = "SENT_BACK", "Sent back, count again"
    POSTED = "POSTED", "Adjusted"
    REJECTED = "REJECTED", "Rejected"
    CANCELLED = "CANCELLED", "Cancelled"
    REVERSED = "REVERSED", "Reversed"


class AuditSheet(BaseModel, OrgOwnedModel):
    """A physical stock verification of one store (4.7). `pool` limits it to one stock category (null: all). The lines
    keep the system quantity as it was when the count started; approval posts one core adjustment (`adjustment`) for the
    lines whose counted quantity differs."""

    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    pool = models.ForeignKey("inventory.StockPool", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    ref_no = models.CharField(max_length=40)
    team_bn = models.CharField(max_length=300, blank=True)
    stage = models.CharField(max_length=10, choices=AuditStage.choices, default=AuditStage.COUNTING)
    started_at = models.DateTimeField()
    submitted_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=500, blank=True)  # the approver's comment on a rejection
    adjustment = models.OneToOneField(
        "inventory.StockDocument", null=True, blank=True, on_delete=models.PROTECT, related_name="br_audit"
    )
    # papers whose hold ended because the count found less than was held for them: `[{type, id, number, item_code}]`
    released = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization", "ref_no"], name="br_audit_ref_unique"),
            # One open count per store and category, and one for the whole store (review 4 N2, D-BR-066).
            models.UniqueConstraint(
                fields=["office", "pool"],
                condition=Q(stage="COUNTING", pool__isnull=False),
                name="br_audit_one_open_pool",
            ),
            models.UniqueConstraint(
                fields=["office"], condition=Q(stage="COUNTING", pool__isnull=True), name="br_audit_one_open_all"
            ),
        ]
        indexes = [models.Index(fields=["office", "stage"], name="br_audit_office_stage_idx")]


class AuditLine(BaseModel, OrgOwnedModel):
    """One item, category and condition on a sheet. `system_qty` is frozen at the start; `counted_qty` is null until
    entered (an uncounted line is left alone, never adjusted)."""

    sheet = models.ForeignKey(AuditSheet, on_delete=models.CASCADE, related_name="lines")
    item = models.ForeignKey("masterdata.Item", on_delete=models.PROTECT, related_name="+")
    pool = models.ForeignKey("inventory.StockPool", on_delete=models.PROTECT, related_name="+")
    grade = models.ForeignKey("inventory.StockGrade", on_delete=models.PROTECT, related_name="+")
    system_qty = models.DecimalField(max_digits=14, decimal_places=3)
    counted_qty = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    reason_bn = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["sheet", "item", "pool", "grade"], name="br_audit_line_unique"),
            models.CheckConstraint(
                condition=Q(counted_qty__isnull=True) | Q(counted_qty__gte=0), name="br_audit_counted_not_negative"
            ),
        ]


class BrFormDraft(BaseModel, OrgOwnedModel):
    """A person's unsent form (D-BR-059): what the screen holds, kept on the server so another device can carry on.
    It is never a document and holds no stock; the server checks everything again when the form is sent."""

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="+")
    key = models.CharField(max_length=80)  # e.g. `direct-out:SSAE/WAY-CML`
    data = models.JSONField(default=dict)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "key"], name="uniq_br_form_draft_user_key")]


class ReversalStage(models.TextChoices):
    WAITING = "WAITING", "Waiting for approval"
    SENT_BACK = "SENT_BACK", "Sent back for correction"
    DONE = "DONE", "Reversed"
    REJECTED = "REJECTED", "Rejected"
    CANCELLED = "CANCELLED", "Cancelled"


class ReversalRequest(BaseModel, OrgOwnedModel):
    """A store asks to undo a posted paper (13.1). The approval posts the exact opposite in the ledger; the paper, its
    reversal and this request all stay. `kind` and `paper_id` name the BR paper (`services_reverse.KINDS`)."""

    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=20)
    paper_id = models.UUIDField()
    number = models.CharField(max_length=60)  # the number people know the paper by
    transaction = models.ForeignKey("inventory.InventoryTransaction", on_delete=models.PROTECT, related_name="+")
    reversal = models.OneToOneField(
        "inventory.InventoryTransaction", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    reason = models.CharField(max_length=300)
    stage = models.CharField(max_length=10, choices=ReversalStage.choices, default=ReversalStage.WAITING)
    note = models.CharField(max_length=500, blank=True)  # the approver's words

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["office", "stage"], name="br_reversal_office_stage_idx")]
        constraints = [
            models.UniqueConstraint(
                fields=["transaction"],
                condition=Q(stage__in=["WAITING", "SENT_BACK"]),
                name="br_reversal_one_open",
            )
        ]


# ---------------------------------------------------------------- memo numbers (14.1, docs/modules/memo_numbers.md)
class MemoKind(models.TextChoices):
    MAIN = "MAIN", "Every paper without a number of its own"
    CHALLAN = "CHALLAN", "Challan"
    GATE_PASS = "GATE_PASS", "Gate pass"
    TRANSFER_ORDER = "TRANSFER_ORDER", "Transfer order"
    MONTHLY_RETURN = "MONTHLY_RETURN", "Monthly return"


class MemoFile(BaseModel, OrgOwnedModel):
    """One official file number, for example `54.01.0000.207.53.003.23`. It belongs to one store and is never given to
    another. Kept in Latin digits; papers print it in Bangla."""

    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    digits = models.PositiveSmallIntegerField()  # 18 or 22
    text = models.CharField(max_length=40)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization", "text"], name="uniq_br_memo_file"),
            models.CheckConstraint(condition=Q(digits__in=(18, 22)), name="br_memo_file_digits"),
        ]

    def __str__(self) -> str:
        return self.text


class MemoAssignment(BaseModel, OrgOwnedModel):
    """From `valid_from` on, papers of this kind of the store carry this file number."""

    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=20, choices=MemoKind.choices)
    file = models.ForeignKey(MemoFile, on_delete=models.PROTECT, related_name="assignments")
    valid_from = models.DateField()
    reason = models.CharField(max_length=300)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["office", "kind", "valid_from"], name="uniq_br_memo_assignment"),
        ]


class MemoCounter(BaseModel, OrgOwnedModel):
    """The last issue number of a file in one year. Changed only while the file row is locked."""

    file = models.ForeignKey(MemoFile, on_delete=models.PROTECT, related_name="+")
    year = models.PositiveSmallIntegerField()
    last = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["file", "year"], name="uniq_br_memo_counter")]


class MemoState(models.TextChoices):
    GIVEN = "GIVEN", "Given"
    CANCELLED = "CANCELLED", "Cancelled"


class MemoEntry(BaseModel, OrgOwnedModel):
    """One line of the register. The issue numbers restart on 1 January, so a number is told apart by number and year
    (D-BR-138). Nothing is ever deleted here."""

    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    file = models.ForeignKey(MemoFile, on_delete=models.PROTECT, related_name="entries")
    year = models.PositiveSmallIntegerField()
    seq = models.PositiveIntegerField()
    number = models.CharField(max_length=40)
    kind = models.CharField(max_length=20, choices=MemoKind.choices)
    given_on = models.DateField()  # in Dhaka
    receiver_bn = models.CharField(max_length=200, blank=True)
    receiver_en = models.CharField(max_length=200, blank=True)
    paper_type = models.CharField(max_length=30)  # direct_out, requisition_issue, transfer, monthly_return
    paper_id = models.UUIDField()
    state = models.CharField(max_length=10, choices=MemoState.choices, default=MemoState.GIVEN)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["file", "year", "seq"], name="uniq_br_memo_entry"),
            models.CheckConstraint(condition=Q(seq__gte=1) & ~Q(kind="MAIN"), name="br_memo_entry_valid"),
        ]
        indexes = [
            models.Index(fields=["office", "-given_on"], name="br_memo_office_day_idx"),
            models.Index(fields=["number", "year"], name="br_memo_number_idx"),
            models.Index(fields=["paper_id"], name="br_memo_paper_idx"),
        ]
