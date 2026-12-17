"""Serializers of the master data API. Output serializers are read-only; the input ones validate shape only, and the
services decide everything else (own organization, active, depth, cycles)."""

from __future__ import annotations

from rest_framework import serializers

from ..models import UOM, Brand, Category, ItemType, Manufacturer, Tracking, UomClass, UOMConversion

_MASTER = ["id", "code", "name_en", "name_bn", "is_active", "created_at", "updated_at"]


class UOMSerializer(serializers.ModelSerializer[UOM]):
    class Meta:
        model = UOM
        fields = [*_MASTER, "symbol", "uom_class", "decimals_allowed"]
        read_only_fields = fields


class _Names(serializers.Serializer[None]):
    name_en = serializers.CharField(max_length=200)
    name_bn = serializers.CharField(max_length=200, required=False, allow_blank=True)


class UOMInputSerializer(_Names):
    code = serializers.CharField(max_length=40)
    symbol = serializers.CharField(max_length=20, required=False, allow_blank=True)
    uom_class = serializers.ChoiceField(choices=UomClass.choices)
    decimals_allowed = serializers.BooleanField(required=False)


class UOMUpdateSerializer(UOMInputSerializer):
    def get_fields(self) -> dict[str, serializers.Field]:  # code and class are fixed once created
        fields = super().get_fields()
        for name in ("code", "uom_class"):
            fields.pop(name)
        return fields


class ConversionSerializer(serializers.ModelSerializer[UOMConversion]):
    from_code = serializers.CharField(source="from_uom.code", read_only=True)
    to_code = serializers.CharField(source="to_uom.code", read_only=True)

    class Meta:
        model = UOMConversion
        fields = ["id", "from_uom", "from_code", "to_uom", "to_code", "factor", "item_id", "is_active"]
        read_only_fields = fields


class ConversionInputSerializer(serializers.Serializer[None]):
    from_uom = serializers.UUIDField()
    to_uom = serializers.UUIDField()
    factor = serializers.DecimalField(max_digits=24, decimal_places=12, min_value=0)
    # FUTURE(3.2): `item` (a rule for one item, the only way to join units of different classes)


class ConversionUpdateSerializer(serializers.Serializer[None]):
    factor = serializers.DecimalField(max_digits=24, decimal_places=12, min_value=0)


class CategorySerializer(serializers.ModelSerializer[Category]):
    depth = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = [*_MASTER, "parent", "path", "depth"]
        read_only_fields = fields


class CategoryInputSerializer(_Names):
    code = serializers.CharField(max_length=40)
    parent = serializers.UUIDField(required=False, allow_null=True)  # type: ignore[assignment]


class CategoryUpdateSerializer(_Names):
    name_en = serializers.CharField(max_length=200, required=False)


class CategoryMoveSerializer(serializers.Serializer[None]):
    parent = serializers.UUIDField(allow_null=True)  # type: ignore[assignment]


class CategoryNodeSerializer(serializers.Serializer[None]):
    id = serializers.UUIDField()
    code = serializers.CharField()
    name_en = serializers.CharField()
    name_bn = serializers.CharField(allow_blank=True)
    parent = serializers.UUIDField(allow_null=True)  # type: ignore[assignment]
    depth = serializers.IntegerField()
    is_active = serializers.BooleanField()
    children = serializers.ListField(child=serializers.DictField(), help_text="Same shape, recursively.")


class ItemTypeSerializer(serializers.ModelSerializer[ItemType]):
    class Meta:
        model = ItemType
        fields = [
            *_MASTER, "default_tracking_mode", "default_uom", "default_category", "is_returnable_default",
        ]  # fmt: skip
        read_only_fields = fields


class ItemTypeInputSerializer(_Names):
    code = serializers.CharField(max_length=40)
    default_tracking_mode = serializers.ChoiceField(choices=Tracking.choices, required=False)
    default_uom = serializers.UUIDField(required=False, allow_null=True)
    default_category = serializers.UUIDField(required=False, allow_null=True)
    is_returnable_default = serializers.BooleanField(required=False)


class ItemTypeUpdateSerializer(ItemTypeInputSerializer):
    name_en = serializers.CharField(max_length=200, required=False)

    def get_fields(self) -> dict[str, serializers.Field]:
        fields = super().get_fields()
        fields.pop("code")
        return fields


class BrandSerializer(serializers.ModelSerializer[Brand]):
    class Meta:
        model = Brand
        fields = [*_MASTER, "country"]
        read_only_fields = fields


class ManufacturerSerializer(serializers.ModelSerializer[Manufacturer]):
    class Meta:
        model = Manufacturer
        fields = [*_MASTER, "country"]
        read_only_fields = fields


class PartnerInputSerializer(_Names):
    code = serializers.CharField(max_length=40)
    country = serializers.CharField(max_length=80, required=False, allow_blank=True)


class PartnerUpdateSerializer(_Names):
    name_en = serializers.CharField(max_length=200, required=False)
    country = serializers.CharField(max_length=80, required=False, allow_blank=True)
