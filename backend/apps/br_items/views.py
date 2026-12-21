"""br_items: thin DRF views. Office-bound rows are read and written only inside the offices the caller reaches with the
permission the endpoint needs; an office outside it is a 404. Item-wide data (the profile, the default reorder level)
needs an organization-wide scope to change, like core's master data."""

from __future__ import annotations

import uuid
from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.br_org import selectors as org_selectors
from apps.br_org.models import Office
from apps.inventory.models import ItemPool, StockPool
from core.accounts.models import User
from core.common.exceptions import NotFoundError, PermissionDeniedError
from core.organizations.context import current_organization
from core.organizations.models import Organization
from core.rbac.api.permissions import ANY_MEMBER, RequiresPermission

from . import selectors, services
from .serializers import (
    OfficeSettingSerializer,
    OfficeSettingWriteSerializer,
    ProfileSerializer,
    ProfileWriteSerializer,
    ReorderLevelSerializer,
    ReorderWriteSerializer,
)

MANAGE = "br.items.manage"


def _actor(request: Request) -> User:
    return cast(User, request.user)


def _item(request: Request, item_id: uuid.UUID) -> Any:
    item = selectors.item_of(current_organization(request), item_id)
    if item is None:
        raise NotFoundError()
    return item


def _whole_organization(request: Request, organization: Organization) -> None:
    if not org_selectors.user_scope(_actor(request), organization, MANAGE).everything:
        raise PermissionDeniedError(
            "This change needs an organization-wide role.",
            message_bn="এই পরিবর্তনের জন্য পুরো প্রতিষ্ঠানব্যাপী ভূমিকা প্রয়োজন।",
            code="scope_too_narrow",
        )


def _office_in_reach(request: Request, organization: Organization, key: str) -> Office:
    office = org_selectors.office_qs(_actor(request), organization, MANAGE).filter(key=key).first()
    if office is None:
        raise NotFoundError()
    return office


def _profile_data(item: Any) -> dict[str, Any]:
    profile = selectors.profile_of(item)
    pools = [str(p) for p in ItemPool.objects.filter(item=item).values_list("pool_id", flat=True)]
    if profile is None:
        return {
            "gauge": "NA", "rail_section": "", "sanction_scale_default": None, "spec_bn": "", "spec_en": "",
            "legacy_names": [], "allowed_pool_ids": pools,
        }  # fmt: skip
    data = dict(ProfileSerializer(profile).data)
    data["allowed_pool_ids"] = pools
    return data


class ItemProfileView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER, "put": MANAGE}

    @extend_schema(responses=ProfileSerializer)
    def get(self, request: Request, item_id: uuid.UUID) -> Response:
        return Response(_profile_data(_item(request, item_id)))

    @extend_schema(request=ProfileWriteSerializer, responses=ProfileSerializer)
    def put(self, request: Request, item_id: uuid.UUID) -> Response:
        organization = current_organization(request)
        item = _item(request, item_id)
        _whole_organization(request, organization)
        serializer = ProfileWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        pools = data.pop("allowed_pool_ids", None)
        services.save_profile(_actor(request), organization, item.pk, data, pools)
        return Response(_profile_data(item))


class ItemOfficeSettingsView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER, "put": MANAGE}

    @extend_schema(responses=OfficeSettingSerializer(many=True))
    def get(self, request: Request, item_id: uuid.UUID) -> Response:
        organization = current_organization(request)
        item = _item(request, item_id)
        offices = org_selectors.office_qs(_actor(request), organization)
        return Response(OfficeSettingSerializer(selectors.office_settings(item, offices), many=True).data)

    @extend_schema(request=OfficeSettingWriteSerializer, responses=OfficeSettingSerializer)
    def put(self, request: Request, item_id: uuid.UUID) -> Response:
        organization = current_organization(request)
        item = _item(request, item_id)
        serializer = OfficeSettingWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        office = _office_in_reach(request, organization, data.pop("office"))
        row = services.save_office_setting(_actor(request), organization, item.pk, office, data)
        return Response(OfficeSettingSerializer(row).data)


class ItemReorderView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER, "put": MANAGE}

    @extend_schema(responses=ReorderLevelSerializer(many=True))
    def get(self, request: Request, item_id: uuid.UUID) -> Response:
        organization = current_organization(request)
        item = _item(request, item_id)
        offices = org_selectors.office_qs(_actor(request), organization)
        everything = org_selectors.user_scope(_actor(request), organization).everything
        return Response(
            ReorderLevelSerializer(selectors.reorder_levels(item, offices, everything=everything), many=True).data
        )

    @extend_schema(request=ReorderWriteSerializer, responses=ReorderLevelSerializer)
    def put(self, request: Request, item_id: uuid.UUID) -> Response:
        organization = current_organization(request)
        item = _item(request, item_id)
        serializer = ReorderWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        pool = StockPool.objects.for_org(organization).filter(code=str(data["pool"]).upper()).first()
        if pool is None:
            raise NotFoundError()
        key = data.get("office")
        if key:
            office: Office | None = _office_in_reach(request, organization, key)
        else:
            _whole_organization(request, organization)
            office = None
        row = services.save_reorder_level(_actor(request), organization, item.pk, pool.pk, office, data["level"])
        return Response(ReorderLevelSerializer(row).data if row else {"pool": pool.code, "office": key, "level": None})
