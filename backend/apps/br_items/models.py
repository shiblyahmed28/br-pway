"""br_items: BR attributes on core items (docs/DATABASE.md §br_items). Pools and grades are core tables (SI-CR-01)."""

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q

from core.common.models import BaseModel, OrgOwnedModel, VersionedModel


class Gauge(models.TextChoices):
    MG = "MG", "Metre gauge"
    BG = "BG", "Broad gauge"
    DG = "DG", "Dual gauge"
    NA = "NA", "Not applicable"


class BrItemProfile(BaseModel, OrgOwnedModel):
    """The BR side of a core item (one to one). The pools an item may be held in are core's `ItemPool` rows; this model
    does not copy them (D-BR-023)."""

    item = models.OneToOneField("masterdata.Item", on_delete=models.CASCADE, related_name="br_profile")
    gauge = models.CharField(max_length=2, choices=Gauge.choices, default=Gauge.NA)
    rail_section = models.CharField(max_length=20, blank=True)  # 50, 60R, 75R, 75A, 90A, BS, ISR...
    sanction_scale_default = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    spec_bn = models.TextField(blank=True)
    spec_en = models.TextField(blank=True)
    legacy_names = ArrayField(models.CharField(max_length=200), default=list, blank=True)

    def __str__(self) -> str:
        return f"profile of {self.item_id}"


class ItemOfficeSetting(BaseModel, OrgOwnedModel):
    """An office's own sanction scale for an item (overrides the default) and whether the office stocks it."""

    item = models.ForeignKey("masterdata.Item", on_delete=models.CASCADE, related_name="+")
    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    sanction_scale = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    is_enabled = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["item", "office"], name="uniq_br_itemofficesetting")]


class ReorderLevel(BaseModel, OrgOwnedModel):
    """The level of an item in a pool. `office` null is the default for all offices; an office row overrides it."""

    item = models.ForeignKey("masterdata.Item", on_delete=models.CASCADE, related_name="+")
    pool = models.ForeignKey("inventory.StockPool", on_delete=models.PROTECT, related_name="+")
    office = models.ForeignKey("br_org.Office", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    level = models.DecimalField(max_digits=14, decimal_places=3)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["item", "pool", "office"], name="uniq_br_reorder_office"),
            models.UniqueConstraint(
                fields=["item", "pool"], condition=Q(office__isnull=True), name="uniq_br_reorder_default"
            ),
            models.CheckConstraint(condition=Q(level__gte=0), name="br_reorder_level_not_negative"),
        ]


class ReorderCrossing(BaseModel, OrgOwnedModel):
    """The last known side of a reorder level for one item, pool and office, so the event goes out once per crossing."""

    item = models.ForeignKey("masterdata.Item", on_delete=models.CASCADE, related_name="+")
    pool = models.ForeignKey("inventory.StockPool", on_delete=models.CASCADE, related_name="+")
    office = models.ForeignKey("br_org.Office", on_delete=models.CASCADE, related_name="+")
    is_below = models.BooleanField(default=False)
    changed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["item", "pool", "office"], name="uniq_br_reorder_crossing")]


# ---------------------------------------------------------------- the clean-up of the pilot list (3.2)
class BatchStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    APPROVED = "APPROVED", "Approved and imported"


class Decision(models.TextChoices):
    NEW = "NEW", "Create a new item"
    MERGE = "MERGE", "Merge into an existing item"
    SKIP = "SKIP", "Leave out"


class CleanupBatch(BaseModel, OrgOwnedModel):
    """One run of the clean-up over a source file. Nothing is imported until the batch is approved."""

    source_name = models.CharField(max_length=200)
    status = models.CharField(max_length=10, choices=BatchStatus.choices, default=BatchStatus.DRAFT)
    raw_rows = models.PositiveIntegerField(default=0)
    approved_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    report = models.JSONField(default=dict, blank=True)  # counts at approval: items created, merged, pools set


class CleanupGroup(BaseModel, OrgOwnedModel):
    """Rows whose names are the same after clean-up: one suggested item. The decision and the edited values are the
    administrator's; `key` is the normal form the rows were grouped by and never changes."""

    batch = models.ForeignKey(CleanupBatch, on_delete=models.CASCADE, related_name="groups")
    key = models.CharField(max_length=300)
    name_bn = models.CharField(max_length=200)  # the item name; editable in the review
    name_en = models.CharField(max_length=200, blank=True)
    group_code = models.CharField(max_length=10)  # the item group (core category): RAIL, SLPR, FISH, PNC, FAST, MISC
    pool_codes = ArrayField(models.CharField(max_length=10), default=list)  # the pools of its rows; editable
    unit_code = models.CharField(max_length=20, default="NOS")
    gauge = models.CharField(max_length=2, choices=Gauge.choices, default=Gauge.NA)
    rail_section = models.CharField(max_length=20, blank=True)
    decision = models.CharField(max_length=6, choices=Decision.choices, default=Decision.NEW)
    merge_item = models.ForeignKey("masterdata.Item", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    item = models.ForeignKey("masterdata.Item", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    flagged = models.BooleanField(default=False)
    flag_reasons = ArrayField(models.CharField(max_length=40), default=list, blank=True)
    decided_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["key"]
        constraints = [models.UniqueConstraint(fields=["batch", "key"], name="uniq_br_cleanup_group_key")]


class CleanupRow(BaseModel, OrgOwnedModel):
    """One line of the source file, as it was and as it was read."""

    batch = models.ForeignKey(CleanupBatch, on_delete=models.CASCADE, related_name="rows")
    group = models.ForeignKey(CleanupGroup, on_delete=models.CASCADE, related_name="rows")
    line_no = models.PositiveIntegerField()
    raw_name = models.CharField(max_length=300)
    raw_category = models.CharField(max_length=100)
    raw_condition = models.CharField(max_length=40)
    pool_code = models.CharField(max_length=10, blank=True)  # blank: the category is none of the five
    grade_code = models.CharField(max_length=10)
    flagged = models.BooleanField(default=False)
    flag_reason = models.CharField(max_length=40, blank=True)  # null_condition, unknown_pool, condition_in_name

    class Meta:
        ordering = ["line_no"]
        constraints = [models.UniqueConstraint(fields=["batch", "line_no"], name="uniq_br_cleanup_row_line")]


# ---------------------------------------------------------------- opening stock (3.4)
class OpeningStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    SUBMITTED = "SUBMITTED", "Waiting for approval"
    APPROVED = "APPROVED", "Approved"
    LOCKED = "LOCKED", "Locked"


class OpeningSession(BaseModel, OrgOwnedModel, VersionedModel):
    """One per office: the balances it starts with. The version rises with every change, so an approval of an older
    draft counts for nothing (core's approval engine checks it)."""

    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=10, choices=OpeningStatus.choices, default=OpeningStatus.DRAFT)
    submitted_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    core_document_id = models.UUIDField(null=True, blank=True)  # the core opening transaction
    send_back_note = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "office"], name="uniq_br_opening_office")]


class OpeningLine(BaseModel, OrgOwnedModel):
    session = models.ForeignKey(OpeningSession, on_delete=models.CASCADE, related_name="lines")
    item = models.ForeignKey("masterdata.Item", on_delete=models.PROTECT, related_name="+")
    pool = models.ForeignKey("inventory.StockPool", on_delete=models.PROTECT, related_name="+")
    grade = models.ForeignKey("inventory.StockGrade", on_delete=models.PROTECT, related_name="+")
    qty = models.DecimalField(max_digits=14, decimal_places=3)
    unit_rate = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)

    class Meta:
        ordering = ["item__code", "pool__code", "grade__code"]
        constraints = [
            models.UniqueConstraint(fields=["session", "item", "pool", "grade"], name="uniq_br_opening_line"),
            models.CheckConstraint(condition=Q(qty__gt=0), name="br_opening_qty_positive"),
            models.CheckConstraint(
                condition=Q(unit_rate__isnull=True) | Q(unit_rate__gte=0), name="br_opening_rate_not_negative"
            ),
        ]
