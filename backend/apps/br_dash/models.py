"""br_dash: one row per store and day, filled by the nightly job (docs/modules/br_dash.md, docs/DATABASE.md)."""

from django.db import models

from core.common.models import BaseModel, OrgOwnedModel


class DailySnapshot(BaseModel, OrgOwnedModel):
    """The state of one store at the end of one Dhaka day, kept so the trend charts do not scan the ledger."""

    office = models.ForeignKey("br_org.Office", on_delete=models.PROTECT, related_name="+")
    day = models.DateField()
    value = models.DecimalField(max_digits=16, decimal_places=2, default=0)  # the sum of value times the grade factor
    items = models.PositiveIntegerField(default=0)  # lines (item + pool + grade) with stock
    below_reorder = models.PositiveIntegerField(default=0)
    out_of_stock = models.PositiveIntegerField(default=0)
    receipts_qty = models.DecimalField(max_digits=16, decimal_places=3, default=0)  # that day's receipts
    issues_qty = models.DecimalField(max_digits=16, decimal_places=3, default=0)  # that day's issues
    receipts_value = models.DecimalField(max_digits=18, decimal_places=2, default=0)  # BDT, reversed ones left out
    issues_value = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    # False for a backfilled day that only carries receipts and issues: its value and counts are not a real state
    has_state = models.BooleanField(default=True)

    class Meta:
        ordering = ["day"]
        constraints = [models.UniqueConstraint(fields=["office", "day"], name="uniq_br_snapshot_office_day")]
        indexes = [models.Index(fields=["organization", "day"], name="br_snapshot_org_day")]
