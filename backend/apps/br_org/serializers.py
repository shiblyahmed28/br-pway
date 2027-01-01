"""br_org: serializers (input checks and output shape only; the rules are in services.py)."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from core.rbac import selectors as rbac_selectors

from . import selectors
from .models import BrRoleProfile, DashboardType, Office, OfficeStatus, RoleType, ScopeMode


class BrConfigSerializer(serializers.Serializer[selectors.BrConfig]):
    demo_mode = serializers.BooleanField()
    default_lang = serializers.ChoiceField(choices=["bn", "en"])
    logo_url = serializers.CharField()
    debug = serializers.BooleanField()


class OfficeSerializer(serializers.ModelSerializer[Office]):
    level = serializers.CharField(source="level.code")
    parent = serializers.CharField(source="parent.key", default=None)  # type: ignore[assignment]  # DRF names its own `parent`
    has_store = serializers.SerializerMethodField()

    class Meta:
        model = Office
        fields = (
            "key", "display_code", "level", "parent", "name_bn", "name_en", "place_bn", "place_en", "status",
            "station_code", "lat", "lon", "address", "phone", "email", "sort", "has_store", "live_since",
        )  # fmt: skip

    def get_has_store(self, obj: Office) -> bool:
        return obj.warehouse_id is not None


class OfficeCreateSerializer(serializers.Serializer[dict[str, Any]]):
    level = serializers.CharField(max_length=20)
    parent = serializers.CharField(  # type: ignore[assignment]
        max_length=40, allow_null=True, required=False, default=None
    )
    display_code = serializers.CharField(max_length=12)
    name_bn = serializers.CharField(max_length=200)
    name_en = serializers.CharField(max_length=200)
    status = serializers.ChoiceField(choices=OfficeStatus.choices, required=False)
    den_number = serializers.IntegerField(required=False, allow_null=True, default=None)
    station_code = serializers.CharField(max_length=20, required=False, allow_null=True, allow_blank=True)
    lat = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    lon = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    address = serializers.CharField(max_length=300, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    email = serializers.CharField(max_length=254, required=False, allow_blank=True)
    sort = serializers.IntegerField(required=False)


class OfficeUpdateSerializer(serializers.Serializer[dict[str, Any]]):
    name_bn = serializers.CharField(max_length=200, required=False)
    name_en = serializers.CharField(max_length=200, required=False)
    status = serializers.ChoiceField(choices=OfficeStatus.choices, required=False)
    parent = serializers.CharField(max_length=40, required=False)  # type: ignore[assignment]
    station_code = serializers.CharField(max_length=20, required=False, allow_null=True, allow_blank=True)
    lat = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    lon = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    address = serializers.CharField(max_length=300, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    email = serializers.CharField(max_length=254, required=False, allow_blank=True)
    sort = serializers.IntegerField(required=False)


class RoleWriteSerializer(serializers.Serializer[dict[str, Any]]):
    """Create (`template` = a post of the office's level, or leave it out for a custom role) and edit."""

    template = serializers.CharField(max_length=20, required=False, allow_null=True)
    post = serializers.CharField(max_length=20, required=False)
    name_en = serializers.CharField(max_length=100, required=False)
    name_bn = serializers.CharField(max_length=100, required=False)
    role_type = serializers.ChoiceField(choices=RoleType.choices, required=False)
    dashboard_type = serializers.ChoiceField(choices=DashboardType.choices, required=False)
    permissions = serializers.ListField(child=serializers.CharField(max_length=80), required=False)
    scope_mode = serializers.ChoiceField(choices=ScopeMode.choices, required=False)
    auto_include = serializers.BooleanField(required=False)
    own_records_only = serializers.BooleanField(required=False)
    map_view = serializers.BooleanField(required=False)
    map_edit = serializers.BooleanField(required=False)
    extra_offices = serializers.ListField(child=serializers.CharField(max_length=40), required=False)
    excluded_offices = serializers.ListField(child=serializers.CharField(max_length=40), required=False)


class RoleSerializer(serializers.ModelSerializer[BrRoleProfile]):
    code = serializers.CharField(source="role.code")
    name_en = serializers.CharField(source="role.name_en")
    name_bn = serializers.CharField(source="role.name_bn")
    is_active = serializers.BooleanField(source="role.is_active")
    office = serializers.CharField(source="office.key")
    permissions = serializers.SerializerMethodField()
    extra_offices = serializers.SerializerMethodField()
    excluded_offices = serializers.SerializerMethodField()
    reaches_stores = serializers.SerializerMethodField()
    holders = serializers.SerializerMethodField()

    class Meta:
        model = BrRoleProfile
        fields = (
            "code", "name_en", "name_bn", "is_active", "office", "post", "role_type", "dashboard_type", "scope_mode",
            "auto_include", "own_records_only", "map_view", "map_edit", "permissions", "extra_offices",
            "excluded_offices", "reaches_stores", "holders",
        )  # fmt: skip

    def get_permissions(self, obj: BrRoleProfile) -> list[str]:
        return sorted(rbac_selectors.role_permission_codes(obj.role))

    def get_extra_offices(self, obj: BrRoleProfile) -> list[str]:
        return sorted(o.key for o in obj.extra_offices.all())

    def get_excluded_offices(self, obj: BrRoleProfile) -> list[str]:
        return sorted(o.key for o in obj.excluded_offices.all())

    def get_reaches_stores(self, obj: BrRoleProfile) -> int:
        return selectors.role_reach_count(obj)

    def get_holders(self, obj: BrRoleProfile) -> list[dict[str, Any]]:
        return selectors.role_holders(obj.role)
