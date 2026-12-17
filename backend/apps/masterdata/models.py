"""Master data building blocks: units, conversions, categories, item types, brands, manufacturers (3.1).

Every row belongs to one organization, is soft-deleted (`is_active`) and keeps the code it was created with. Items and
custom fields come in 3.2; `FUTURE` comments mark where they attach.
"""

from __future__ import annotations

from django.db import models
from django.db.models import F, Q

from core.common.models import BaseModel, OrgOwnedModel, SoftDeleteModel


class _Master(BaseModel, OrgOwnedModel, SoftDeleteModel):
    code = models.CharField(max_length=40)
    name_en = models.CharField(max_length=200)
    name_bn = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        abstract = True
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} {self.name_en}"


class UomClass(models.TextChoices):
    COUNT = "COUNT", "Count"
    WEIGHT = "WEIGHT", "Weight"
    LENGTH = "LENGTH", "Length"
    VOLUME = "VOLUME", "Volume"
    AREA = "AREA", "Area"
    TIME = "TIME", "Time"
    OTHER = "OTHER", "Other"


class UOM(_Master):
    symbol = models.CharField(max_length=20, blank=True, default="")
    uom_class = models.CharField(max_length=10, choices=UomClass.choices)
    decimals_allowed = models.BooleanField(default=False)  # FUTURE(5.2): the posting service refuses 1.5 PCS

    class Meta(_Master.Meta):
        constraints = [models.UniqueConstraint(fields=["organization", "code"], name="uniq_uom_code_per_org")]


class UOMConversion(BaseModel, OrgOwnedModel, SoftDeleteModel):
    """`1 from_uom = factor to_uom`. Generic (no item), or item-specific, which wins and is the only way to cross
    classes (e.g. 1 ROLL of this wire = 90 M)."""

    from_uom = models.ForeignKey(UOM, on_delete=models.PROTECT, related_name="+")
    to_uom = models.ForeignKey(UOM, on_delete=models.PROTECT, related_name="+")
    factor = models.DecimalField(max_digits=24, decimal_places=12)
    item_id = models.UUIDField(null=True, blank=True)  # FUTURE(3.2): becomes a FK to items

    class Meta:
        ordering = ["from_uom__code", "to_uom__code"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "from_uom", "to_uom", "item_id"],
                nulls_distinct=False,
                name="uniq_uom_conversion",
            ),
            models.CheckConstraint(condition=Q(factor__gt=0), name="uom_conversion_factor_positive"),
            models.CheckConstraint(condition=~Q(from_uom=F("to_uom")), name="uom_conversion_two_units"),
        ]

    def __str__(self) -> str:
        return f"1 {self.from_uom_id} = {self.factor} {self.to_uom_id}"


class Category(_Master):
    """A node of the category tree. `path` is the ids of the ancestors and the node, `/a/b/c/`, so a subtree is one
    `startswith` query and the depth is the number of ids."""

    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    path = models.CharField(max_length=600, editable=False, default="")

    class Meta(_Master.Meta):
        constraints = [models.UniqueConstraint(fields=["organization", "code"], name="uniq_category_code_per_org")]
        indexes = [models.Index(fields=["organization", "path"], name="category_org_path_idx")]

    @property
    def depth(self) -> int:
        return self.path.count("/") - 1


class Tracking(models.TextChoices):
    BULK = "BULK", "Bulk (quantity only)"
    LOT = "LOT", "Lot or batch"
    SERIALIZED = "SERIALIZED", "Serialized"


class ItemType(_Master):
    default_tracking_mode = models.CharField(max_length=12, choices=Tracking.choices, default=Tracking.BULK)
    default_uom = models.ForeignKey(UOM, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    default_category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    is_returnable_default = models.BooleanField(default=False)
    # FUTURE(7.3): identification policy. FUTURE(3.2): custom field set.

    class Meta(_Master.Meta):
        constraints = [models.UniqueConstraint(fields=["organization", "code"], name="uniq_item_type_code_per_org")]


class Brand(_Master):
    country = models.CharField(max_length=80, blank=True, default="")

    class Meta(_Master.Meta):
        constraints = [models.UniqueConstraint(fields=["organization", "code"], name="uniq_brand_code_per_org")]


class Manufacturer(_Master):
    country = models.CharField(max_length=80, blank=True, default="")

    class Meta(_Master.Meta):
        constraints = [models.UniqueConstraint(fields=["organization", "code"], name="uniq_manufacturer_code_per_org")]
