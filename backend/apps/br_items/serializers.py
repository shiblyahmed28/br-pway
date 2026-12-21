"""br_items serializers: input checks and output shape only; the rules are in services.py."""

from __future__ import annotations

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
