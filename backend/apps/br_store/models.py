"""br_store: store settings tables (docs/DATABASE.md §br_store). Later prompts add the stock-flow tables here."""

from django.db import models
from django.db.models import Q

from core.common.models import BaseModel, OrgOwnedModel


class OfficeEnforcement(BaseModel, OrgOwnedModel):
    """One office's answer for one transaction type. A null column means "use the system default" (BR rule 4).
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
    """What one store may issue without going up the chain: per item or per pool (exactly one), per issue and per
    month, by quantity and/or value. A blank measure is not limited. `tiers` say who must approve above the limit:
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
