"""br_map: request bodies for editing (8.4). Responses are the plain dicts of selectors."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from .models import Gauge, PlaceKind, StationType, Track


class StationUpdateSerializer(serializers.Serializer[dict[str, Any]]):
    name_bn = serializers.CharField(max_length=150, required=False)
    name_en = serializers.CharField(max_length=150, required=False)
    type = serializers.ChoiceField(choices=StationType.choices, required=False)
    platforms = serializers.IntegerField(min_value=0, max_value=99, required=False, allow_null=True)
    elevation_m = serializers.DecimalField(max_digits=7, decimal_places=2, required=False, allow_null=True)
    address = serializers.CharField(required=False, allow_blank=True)
    zone = serializers.CharField(max_length=60, required=False, allow_blank=True)
    details_bn = serializers.CharField(required=False, allow_blank=True)
    details_en = serializers.CharField(required=False, allow_blank=True)
    active = serializers.BooleanField(required=False)


class LineUpdateSerializer(serializers.Serializer[dict[str, Any]]):
    name_bn = serializers.CharField(max_length=200, required=False)
    name_en = serializers.CharField(max_length=200, required=False)
    gauge = serializers.ChoiceField(choices=Gauge.choices, required=False)
    track = serializers.ChoiceField(choices=Track.choices, required=False)
    traction = serializers.CharField(max_length=30, required=False, allow_blank=True)
    mps_kmh = serializers.IntegerField(min_value=0, max_value=400, required=False, allow_null=True)
    details_bn = serializers.CharField(required=False, allow_blank=True)
    details_en = serializers.CharField(required=False, allow_blank=True)


class SegmentUpdateSerializer(serializers.Serializer[dict[str, Any]]):
    gauge = serializers.ChoiceField(choices=[*Gauge.choices, ("", "")], required=False)
    track = serializers.ChoiceField(choices=[*Track.choices, ("", "")], required=False)
    mps_kmh = serializers.IntegerField(min_value=0, max_value=400, required=False, allow_null=True)


class PlaceUpdateSerializer(serializers.Serializer[dict[str, Any]]):
    kind = serializers.ChoiceField(choices=PlaceKind.choices, required=False)
    name_bn = serializers.CharField(max_length=150, required=False)
    name_en = serializers.CharField(max_length=150, required=False)
    lat = serializers.DecimalField(max_digits=9, decimal_places=6, required=False)
    lon = serializers.DecimalField(max_digits=9, decimal_places=6, required=False)
    line = serializers.CharField(max_length=20, required=False, allow_blank=True, allow_null=True)
    km = serializers.DecimalField(max_digits=8, decimal_places=3, required=False, allow_null=True)
    details_bn = serializers.CharField(required=False, allow_blank=True)
    details_en = serializers.CharField(required=False, allow_blank=True)
    active = serializers.BooleanField(required=False)


class PlaceCreateSerializer(PlaceUpdateSerializer):
    kind = serializers.ChoiceField(choices=PlaceKind.choices, required=False, default=PlaceKind.OTHER)
    name_bn = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150)
    lat = serializers.DecimalField(max_digits=9, decimal_places=6)
    lon = serializers.DecimalField(max_digits=9, decimal_places=6)


class JurisdictionRangeSerializer(serializers.Serializer[dict[str, Any]]):
    km_from = serializers.DecimalField(max_digits=8, decimal_places=3)
    km_to = serializers.DecimalField(max_digits=8, decimal_places=3)
    office = serializers.CharField(max_length=40)


class JurisdictionSerializer(serializers.Serializer[dict[str, Any]]):
    ranges = JurisdictionRangeSerializer(many=True)


class SegmentSaveSerializer(SegmentUpdateSerializer):
    """One save of the track drawer: the segment, its line's details and the line's km ranges."""

    line = LineUpdateSerializer(required=False)
    ranges = JurisdictionRangeSerializer(many=True, required=False)
