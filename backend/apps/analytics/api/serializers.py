from __future__ import annotations

from typing import Any

from rest_framework import serializers


class FilterSerializer(serializers.Serializer[dict[str, Any]]):
    """The query of one widget. `warehouse` may be repeated."""

    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    warehouses = serializers.ListField(child=serializers.UUIDField(), required=False, max_length=200)
    category = serializers.UUIDField(required=False)


class PlacedSerializer(serializers.Serializer[dict[str, Any]]):
    code = serializers.CharField(max_length=40)
    x = serializers.IntegerField(min_value=0, max_value=11)
    y = serializers.IntegerField(min_value=0, max_value=500)
    w = serializers.IntegerField(min_value=1, max_value=12)
    h = serializers.IntegerField(min_value=1, max_value=20)
    hidden = serializers.BooleanField(default=False)


class SavedFiltersSerializer(serializers.Serializer[dict[str, Any]]):
    days = serializers.IntegerField(required=False, min_value=1, max_value=1098)
    warehouses = serializers.ListField(child=serializers.UUIDField(), required=False, max_length=200)
    category = serializers.UUIDField(required=False, allow_null=True)


class LayoutSerializer(serializers.Serializer[dict[str, Any]]):
    layout = serializers.ListField(child=PlacedSerializer(), max_length=100)
    filters = SavedFiltersSerializer(required=False)


class RoleLayoutSerializer(LayoutSerializer):
    role = serializers.UUIDField()


def plain(filters: dict[str, Any]) -> dict[str, Any]:
    """Saved filters as JSON can hold them."""
    kept = dict(filters)
    if "warehouses" in kept:
        kept["warehouses"] = [str(x) for x in kept["warehouses"]]
    if kept.get("category"):
        kept["category"] = str(kept["category"])
    return kept
