"""Master data building blocks: units, conversions, categories, item types, brands, manufacturers (3.1).

Every row belongs to one organization, is soft-deleted (`is_active`) and keeps the code it was created with. Items and
custom fields come in 3.2; `FUTURE` comments mark where they attach.
"""

from __future__ import annotations

from django.contrib.postgres.indexes import GinIndex, OpClass
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Upper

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
    item = models.ForeignKey("Item", null=True, blank=True, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["from_uom__code", "to_uom__code"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "from_uom", "to_uom", "item"],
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
    sku_prefix = models.CharField(max_length=20, blank=True, default="")  # items below it get SKUs like ELE-LAP-00001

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
    sku_prefix = models.CharField(max_length=20, blank=True, default="")  # used when the category has none
    # FUTURE(7.3): identification policy. Its custom fields are the definitions with `item_type` set (3.2).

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


class Item(_Master):
    """A stock definition (SKU). `code` is the SKU: system-generated or typed, unique per organization, never changed.
    `tracking_mode` and `base_uom` are locked once `has_movements` (service check and a database trigger)."""

    description = models.TextField(blank=True, default="")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="+")
    item_type = models.ForeignKey(ItemType, on_delete=models.PROTECT, related_name="+")
    brand = models.ForeignKey(Brand, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    manufacturer = models.ForeignKey(Manufacturer, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    base_uom = models.ForeignKey(UOM, on_delete=models.PROTECT, related_name="+")
    purchase_uom = models.ForeignKey(UOM, on_delete=models.PROTECT, related_name="+")
    issue_uom = models.ForeignKey(UOM, on_delete=models.PROTECT, related_name="+")
    tracking_mode = models.CharField(max_length=12, choices=Tracking.choices, default=Tracking.BULK)
    is_returnable = models.BooleanField(default=False)
    shelf_life_days = models.PositiveIntegerField(null=True, blank=True)
    standard_cost = models.DecimalField(max_digits=20, decimal_places=6, null=True, blank=True)
    legacy_code = models.CharField(max_length=60, null=True, blank=True)  # e.g. a BR PL number; unique when set
    hs_code = models.CharField(max_length=20, blank=True, default="")
    has_movements = models.BooleanField(default=False)  # FUTURE(5.2): set by the posting service, never by the API

    class Meta(_Master.Meta):
        constraints = [
            models.UniqueConstraint(fields=["organization", "code"], name="uniq_item_sku_per_org"),
            models.UniqueConstraint(
                fields=["organization", "legacy_code"],
                condition=Q(legacy_code__isnull=False),
                name="uniq_item_legacy_code_per_org",
            ),
            models.CheckConstraint(
                condition=Q(shelf_life_days__isnull=True) | Q(shelf_life_days__gt=0), name="item_shelf_life_positive"
            ),
            models.CheckConstraint(
                condition=Q(standard_cost__isnull=True) | Q(standard_cost__gte=0),
                name="item_standard_cost_not_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "category"], name="item_org_category_idx"),
            models.Index(fields=["organization", "item_type"], name="item_org_type_idx"),
            # Trigram indexes on UPPER(...) so that Django's `icontains` (UPPER(col) LIKE UPPER(%x%)) can use them.
            GinIndex(OpClass(Upper("name_en"), name="gin_trgm_ops"), name="item_name_en_trgm"),
            GinIndex(OpClass(Upper("name_bn"), name="gin_trgm_ops"), name="item_name_bn_trgm"),
            GinIndex(OpClass(Upper("code"), name="gin_trgm_ops"), name="item_sku_trgm"),
            GinIndex(OpClass(Upper("legacy_code"), name="gin_trgm_ops"), name="item_legacy_code_trgm"),
        ]


class SkuCounter(BaseModel, OrgOwnedModel):
    """The next number of one SKU prefix. Unlike document numbers it never restarts with the fiscal year."""

    prefix = models.CharField(max_length=20)
    next_value = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "prefix"], name="uniq_sku_counter_per_org")]


class CustomEntity(models.TextChoices):
    ITEM = "ITEM", "Item"
    ITEM_TYPE = "ITEM_TYPE", "Item type"
    SUPPLIER = "SUPPLIER", "Supplier"
    WAREHOUSE = "WAREHOUSE", "Warehouse"
    LOT = "LOT", "Lot"
    UNIT = "UNIT", "Organization unit"


class FieldType(models.TextChoices):
    TEXT = "TEXT", "Text"
    NUMBER = "NUMBER", "Number"
    DATE = "DATE", "Date"
    BOOL = "BOOL", "Yes / no"
    CHOICE = "CHOICE", "One of a list"
    MULTI = "MULTI", "Several of a list"
    REF = "REF", "Reference to a record"


class RefEntity(models.TextChoices):
    ITEM = "ITEM", "Item"
    CATEGORY = "CATEGORY", "Category"
    BRAND = "BRAND", "Brand"
    MANUFACTURER = "MANUFACTURER", "Manufacturer"


class CustomFieldDefinition(BaseModel, OrgOwnedModel, SoftDeleteModel):
    """A client-defined attribute of one entity (instead of columns per client). For ITEM, `item_type` limits it to the
    items of that type. Values are `CustomFieldValue` rows."""

    entity = models.CharField(max_length=12, choices=CustomEntity.choices)
    item_type = models.ForeignKey(ItemType, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    code = models.CharField(max_length=40)
    label_en = models.CharField(max_length=200)
    label_bn = models.CharField(max_length=200, blank=True, default="")
    data_type = models.CharField(max_length=8, choices=FieldType.choices)
    choices = models.JSONField(default=list, blank=True)  # CHOICE / MULTI: [{"value", "label_en", "label_bn"}]
    ref_entity = models.CharField(max_length=14, choices=RefEntity.choices, blank=True, default="")  # REF only
    is_required = models.BooleanField(default=False)
    is_unique = models.BooleanField(default=False)
    is_searchable = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["entity", "sort_order", "code"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "entity", "code"], name="uniq_custom_field_code")
        ]

    def __str__(self) -> str:
        return f"{self.entity}.{self.code}"


class CustomFieldValue(BaseModel, OrgOwnedModel):
    """One value of one definition for one record (`entity_id`). `value` is the typed JSON (numbers as strings);
    `value_text` is its plain text, used for search and for the uniqueness check."""

    definition = models.ForeignKey(CustomFieldDefinition, on_delete=models.PROTECT, related_name="values")
    entity_id = models.UUIDField()
    value = models.JSONField()
    value_text = models.TextField(blank=True, default="")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["definition", "entity_id"], name="uniq_custom_value_per_record")]
        indexes = [
            models.Index(fields=["organization", "entity_id"], name="custom_value_entity_idx"),
            GinIndex(OpClass(Upper("value_text"), name="gin_trgm_ops"), name="custom_value_text_trgm"),
        ]
