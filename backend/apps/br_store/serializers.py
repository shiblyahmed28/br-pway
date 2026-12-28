"""br_store: DRF serializers (input only; the reads are plain dicts from selectors)."""

from __future__ import annotations

from rest_framework import serializers


class DefaultsWriteSerializer(serializers.Serializer[dict[str, object]]):
    incharge = serializers.DictField(child=serializers.BooleanField(), required=False)
    inspection_transfer = serializers.BooleanField(required=False)
    inspection_min_value = serializers.IntegerField(min_value=0, max_value=10**12, required=False)
    reason = serializers.CharField(max_length=300, allow_blank=True, required=False, default="")


class OverrideWriteSerializer(serializers.Serializer[dict[str, object]]):
    office = serializers.CharField(max_length=100)
    txn_type = serializers.CharField(max_length=30)
    incharge_required = serializers.BooleanField(allow_null=True, required=False, default=None)
    inspection_required = serializers.BooleanField(allow_null=True, required=False, default=None)
    reason = serializers.CharField(max_length=300, allow_blank=True, required=False, default="")


class TierSerializer(serializers.Serializer[dict[str, object]]):
    over_factor = serializers.DecimalField(max_digits=6, decimal_places=2)
    resolver = serializers.CharField(max_length=30)


class LimitWriteSerializer(serializers.Serializer[dict[str, object]]):
    office = serializers.CharField(max_length=100, required=False)
    item = serializers.UUIDField(required=False, allow_null=True)
    pool = serializers.UUIDField(required=False, allow_null=True)
    per_issue_qty = serializers.CharField(allow_null=True, allow_blank=True, required=False)
    per_issue_value = serializers.CharField(allow_null=True, allow_blank=True, required=False)
    per_month_qty = serializers.CharField(allow_null=True, allow_blank=True, required=False)
    per_month_value = serializers.CharField(allow_null=True, allow_blank=True, required=False)
    tiers = TierSerializer(many=True, required=False)


class LimitCopySerializer(serializers.Serializer[dict[str, object]]):
    from_office = serializers.CharField(max_length=100)
    to_offices = serializers.ListField(child=serializers.CharField(max_length=100), min_length=1, max_length=200)
    replace = serializers.BooleanField(required=False, default=False)


class ChainWriteSerializer(serializers.Serializer[dict[str, object]]):
    doc_type = serializers.CharField(max_length=30)
    chain = serializers.ListField(child=serializers.CharField(max_length=30), max_length=6)
    reason = serializers.CharField(max_length=300, allow_blank=True, required=False, default="")


class SubdivWriteSerializer(serializers.Serializer[dict[str, object]]):
    mode = serializers.CharField(max_length=10)
    reason = serializers.CharField(max_length=300, allow_blank=True, required=False, default="")


class WorkTypeWriteSerializer(serializers.Serializer[dict[str, object]]):
    code = serializers.CharField(max_length=30, required=False)
    name_bn = serializers.CharField(max_length=120, required=False)
    name_en = serializers.CharField(max_length=120, allow_blank=True, required=False)
    sort = serializers.IntegerField(min_value=0, max_value=9999, required=False)
    is_active = serializers.BooleanField(required=False)
