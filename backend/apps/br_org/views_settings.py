"""Master settings for the Admin (docs/modules/settings.md). Thin: rules in `services_settings`."""

from __future__ import annotations

from typing import Any, cast

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.organizations.context import current_organization
from core.rbac.api.permissions import RequiresPermission
from core.settings_registry import registry

from . import selectors_settings
from . import services_settings as services

MANAGE = services.MANAGE


class MasterChangeSerializer(serializers.Serializer[dict[str, Any]]):
    value = serializers.JSONField(allow_null=True)  # null: back to the general value or the default
    office = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    reason = serializers.CharField(max_length=300, allow_blank=True, required=False, default="")


class MasterSettingsView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": MANAGE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        services.ensure_admin(cast(User, request.user), organization)
        return Response(selectors_settings.grouped(organization))


class MasterSettingView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": MANAGE, "put": MANAGE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT}, operation_id="br_settings_history")
    def get(self, request: Request, key: str) -> Response:
        """The history of one setting, newest first."""
        organization = current_organization(request)
        services.ensure_admin(cast(User, request.user), organization)
        if not registry.is_registered(key) or registry.definition(key).secret:
            raise NotFoundError()
        return Response(selectors_settings.history(organization, key))

    @extend_schema(request=MasterChangeSerializer, responses={200: OpenApiTypes.OBJECT})
    def put(self, request: Request, key: str) -> Response:
        organization = current_organization(request)
        actor = cast(User, request.user)
        services.ensure_admin(actor, organization)
        serializer = MasterChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        office = services.store_of(organization, data["office"]) if data["office"] else None
        services.change(actor, organization, key, data["value"], reason=data["reason"], office=office)
        return Response(selectors_settings.grouped(organization))
