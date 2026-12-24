"""br_items serializers: input checks and output shape only; the rules are in services.py."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from .models import BrItemProfile, Gauge, ItemOfficeSetting, ReorderLevel


class ProfileSerializer(serializers.ModelSerializer[BrItemProfile]):
    allowed_pool_ids = serializers.ListField(child=serializers.UUIDField(), read_only=True)

    class Meta:
        model = BrItemProfile
        fields = (
            "gauge", "rail_section", "sanction_scale_default", "spec_bn", "spec_en", "legacy_names", "allowed_pool_ids",
        )  # fmt: skip


class ProfileWriteSerializer(serializers.Serializer[dict[str, object]]):
    gauge = serializers.ChoiceField(choices=Gauge.choices, required=False)
    rail_section = serializers.CharField(max_length=20, allow_blank=True, required=False)
    sanction_scale_default = serializers.DecimalField(max_digits=14, decimal_places=3, allow_null=True, required=False)
    spec_bn = serializers.CharField(allow_blank=True, required=False)
    spec_en = serializers.CharField(allow_blank=True, required=False)
    legacy_names = serializers.ListField(child=serializers.CharField(max_length=200), required=False)
    allowed_pool_ids = serializers.ListField(child=serializers.UUIDField(), required=False)


class OfficeSettingSerializer(serializers.ModelSerializer[ItemOfficeSetting]):
    office = serializers.CharField(source="office.key")

    class Meta:
        model = ItemOfficeSetting
        fields = ("office", "sanction_scale", "is_enabled")


class OfficeSettingWriteSerializer(serializers.Serializer[dict[str, object]]):
    office = serializers.CharField(max_length=40)
    sanction_scale = serializers.DecimalField(max_digits=14, decimal_places=3, allow_null=True, required=False)
    is_enabled = serializers.BooleanField(required=False)


class ReorderLevelSerializer(serializers.ModelSerializer[ReorderLevel]):
    pool = serializers.CharField(source="pool.code")
    office = serializers.CharField(source="office.key", default=None)

    class Meta:
        model = ReorderLevel
        fields = ("pool", "office", "level")


class ReorderWriteSerializer(serializers.Serializer[dict[str, object]]):
    pool = serializers.CharField(max_length=20)
    office = serializers.CharField(max_length=40, allow_null=True, required=False)  # null: the default for every office
    level = serializers.DecimalField(max_digits=14, decimal_places=3, allow_null=True)  # null removes the level


# ---------------------------------------------------------------- the clean-up (3.2)
class CleanupBatchSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    source_name = serializers.CharField()
    status = serializers.CharField()
    raw_rows = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    approved_at = serializers.DateTimeField(allow_null=True)
    report = serializers.DictField()


class CleanupGroupSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    key = serializers.CharField()
    name_bn = serializers.CharField()
    name_en = serializers.CharField()
    group_code = serializers.CharField()
    pool_codes = serializers.ListField(child=serializers.CharField())
    unit_code = serializers.CharField()
    gauge = serializers.CharField()
    rail_section = serializers.CharField()
    decision = serializers.CharField()
    merge_item = serializers.UUIDField(source="merge_item_id", allow_null=True)
    merge_item_code = serializers.CharField(source="merge_item.code", default=None)
    item_code = serializers.CharField(source="item.code", default=None)
    flagged = serializers.BooleanField()
    flag_reasons = serializers.ListField(child=serializers.CharField())


class CleanupGroupWriteSerializer(serializers.Serializer[dict[str, object]]):
    group_code = serializers.CharField(max_length=10, required=False)
    name_bn = serializers.CharField(max_length=200, required=False)
    name_en = serializers.CharField(max_length=200, allow_blank=True, required=False)
    pool_codes = serializers.ListField(child=serializers.CharField(max_length=10), required=False)
    unit_code = serializers.CharField(max_length=20, required=False)
    gauge = serializers.ChoiceField(choices=Gauge.choices, required=False)
    rail_section = serializers.CharField(max_length=20, allow_blank=True, required=False)
    decision = serializers.ChoiceField(choices=["NEW", "MERGE", "SKIP"], required=False)
    merge_item = serializers.UUIDField(allow_null=True, required=False)


class MasterRowSerializer(serializers.Serializer[dict[str, object]]):
    id = serializers.UUIDField()
    code = serializers.CharField()
    name_bn = serializers.CharField()
    name_en = serializers.CharField()
    unit = serializers.CharField()
    group = serializers.CharField()
    pools = serializers.ListField(child=serializers.CharField())
    gauge = serializers.CharField()
    rail_section = serializers.CharField()
    sanction_scale_default = serializers.DecimalField(max_digits=14, decimal_places=3, allow_null=True)
    reorder_default = serializers.DecimalField(max_digits=14, decimal_places=3, allow_null=True)
    docs = serializers.IntegerField()


class MasterListSerializer(serializers.Serializer[dict[str, object]]):
    kpis = serializers.DictField(child=serializers.IntegerField())
    count = serializers.IntegerField()
    results = MasterRowSerializer(many=True)


class MasterCreateSerializer(serializers.Serializer[dict[str, object]]):
    name_bn = serializers.CharField(max_length=200)
    name_en = serializers.CharField(max_length=200, allow_blank=True, required=False)
    group_code = serializers.CharField(max_length=10, required=False)
    unit_code = serializers.CharField(max_length=20, required=False)
    gauge = serializers.ChoiceField(choices=Gauge.choices, required=False)
    rail_section = serializers.CharField(max_length=20, allow_blank=True, required=False)
    pool_codes = serializers.ListField(child=serializers.CharField(max_length=10), required=False)
    confirm_similar = serializers.BooleanField(required=False)


class ClassificationWriteSerializer(serializers.Serializer[dict[str, object]]):
    unit_code = serializers.CharField(required=False)
    group_code = serializers.CharField(required=False)


class SimilarSerializer(serializers.Serializer[dict[str, object]]):
    id = serializers.UUIDField()
    code = serializers.CharField()
    name_bn = serializers.CharField()
    name_en = serializers.CharField()
    match = serializers.CharField()


# ---------------------------------------------------------------- opening stock (3.4)
class OpeningLineWriteSerializer(serializers.Serializer[dict[str, object]]):
    item = serializers.UUIDField()
    pool = serializers.CharField(max_length=10)
    grade = serializers.CharField(max_length=10)
    qty = serializers.CharField(allow_blank=True, allow_null=True, required=False)
    unit_rate = serializers.CharField(allow_blank=True, allow_null=True, required=False)


class OpeningLinesWriteSerializer(serializers.Serializer[dict[str, object]]):
    lines = OpeningLineWriteSerializer(many=True)


class OpeningSendBackSerializer(serializers.Serializer[dict[str, object]]):
    comment = serializers.CharField(max_length=500, allow_blank=True, required=False)
