"""br_items: BR attributes on core items (docs/DATABASE.md §br_items). Pools and grades are core tables (SI-CR-01)."""

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q

from core.common.models import BaseModel, OrgOwnedModel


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
