"""br_items: thin DRF views. Office-bound rows are read and written only inside the offices the caller reaches with the
permission the endpoint needs; an office outside it is a 404. Item-wide data (the profile, the default reorder level)
needs an organization-wide scope to change, like core's master data."""

from __future__ import annotations

import uuid
from typing import Any, cast

from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.br_org import selectors as org_selectors
from apps.br_org.models import Office
from apps.inventory.models import ItemPool, StockPool
from core.accounts.models import User
from core.common.exceptions import NotFoundError, PermissionDeniedError, ValidationFailed
from core.organizations.context import current_organization
from core.organizations.models import Organization
from core.rbac.api.permissions import ANY_MEMBER, RequiresPermission

from . import selectors, services, services_master
from . import services_cleanup as cleanup
from .serializers import (
    CleanupBatchSerializer,
    CleanupGroupSerializer,
    CleanupGroupWriteSerializer,
    MasterCreateSerializer,
    MasterListSerializer,
    MasterRowSerializer,
    OfficeSettingSerializer,
    OfficeSettingWriteSerializer,
    ProfileSerializer,
    ProfileWriteSerializer,
    ReorderLevelSerializer,
    ReorderWriteSerializer,
    SimilarSerializer,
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


class ItemMasterView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER, "post": MANAGE}

    @extend_schema(responses=MasterListSerializer)
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        params = request.query_params
        rows, kpis = selectors.item_master(
            organization, q=params.get("q", ""), pool=params.get("pool", ""), gauge=params.get("gauge", "")
        )
        page = max(int(params.get("page", "1") or 1), 1)
        size = min(max(int(params.get("page_size", "25") or 25), 1), 100)
        total = rows.count()
        window = list(rows[(page - 1) * size : page * size])
        return Response(
            {
                "kpis": kpis,
                "count": total,
                "results": MasterRowSerializer(selectors.master_rows(organization, window), many=True).data,
            }
        )

    @extend_schema(request=MasterCreateSerializer, responses=MasterRowSerializer)
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        _whole_organization(request, organization)
        serializer = MasterCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        confirm = bool(data.pop("confirm_similar", False))
        item = services_master.create_item(_actor(request), organization, data, confirm_similar=confirm)
        return Response(MasterRowSerializer(selectors.master_rows(organization, [item])[0]).data, status=201)


class ItemSimilarView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER}

    @extend_schema(responses=SimilarSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(selectors.similar_items(current_organization(request), request.query_params.get("name", "")))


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


# ---------------------------------------------------------------- the clean-up (3.2): organization-wide only
def _cleanup_scope(request: Request) -> Organization:
    organization = current_organization(request)
    _whole_organization(request, organization)
    return organization


def _batch_data(batch: Any) -> dict[str, Any]:
    return dict(CleanupBatchSerializer(batch).data)


class CleanupListView(APIView):
    parser_classes = [JSONParser, MultiPartParser]
    permission_classes = [RequiresPermission]
    required_permission = {"get": MANAGE, "post": MANAGE}

    @extend_schema(responses=CleanupBatchSerializer(many=True))
    def get(self, request: Request) -> Response:
        organization = _cleanup_scope(request)
        return Response([_batch_data(b) for b in selectors.batches(organization)])

    @extend_schema(request=None, responses=CleanupBatchSerializer)
    def post(self, request: Request) -> Response:
        """Upload the tab-separated source file (`file`); the batch is a draft until it is approved."""
        organization = _cleanup_scope(request)
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationFailed(
                "Choose the file.", message_bn="ফাইলটি বেছে নিন।",
                details=[{"field": "file", "code": "required", "message": "Choose the file."}],
            )  # fmt: skip
        try:
            text = upload.read().decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValidationFailed("The file is not UTF-8 text.", message_bn="ফাইলটি UTF-8 টেক্সট নয়।") from None
        batch = cleanup.build_batch(_actor(request), organization, cleanup.parse_tsv(text), upload.name or "upload.tsv")
        return Response(_batch_data(batch), status=201)


class CleanupDetailView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": MANAGE}

    @extend_schema(responses=CleanupBatchSerializer)
    def get(self, request: Request, batch_id: uuid.UUID) -> Response:
        organization = _cleanup_scope(request)
        batch = selectors.batch_of(organization, batch_id)
        if batch is None:
            raise NotFoundError()
        groups = list(
            selectors.groups_of(
                batch, flagged=request.query_params.get("flagged") == "1", q=request.query_params.get("q", "")
            )
        )
        variants = selectors.variants_of([g.pk for g in groups])
        rows = [{**CleanupGroupSerializer(g).data, "variants": variants.get(g.pk, [])} for g in groups]
        return Response({**_batch_data(batch), "report": cleanup.report(batch), "groups": rows})


class CleanupGroupView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"patch": MANAGE}

    @extend_schema(request=CleanupGroupWriteSerializer, responses=CleanupGroupSerializer)
    def patch(self, request: Request, batch_id: uuid.UUID, group_id: uuid.UUID) -> Response:
        organization = _cleanup_scope(request)
        serializer = CleanupGroupWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        group = cleanup.update_group(_actor(request), organization, batch_id, group_id, dict(serializer.validated_data))
        return Response(CleanupGroupSerializer(group).data)


class CleanupApproveView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": MANAGE}

    @extend_schema(request=None, responses=CleanupBatchSerializer)
    def post(self, request: Request, batch_id: uuid.UUID) -> Response:
        organization = _cleanup_scope(request)
        return Response(_batch_data(cleanup.approve_batch(_actor(request), organization, batch_id)))


class CleanupExportView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": MANAGE}

    @extend_schema(responses=bytes)
    def get(self, request: Request, batch_id: uuid.UUID) -> HttpResponse:
        organization = _cleanup_scope(request)
        batch = selectors.batch_of(organization, batch_id)
        if batch is None:
            raise NotFoundError()
        response = HttpResponse(
            cleanup.export_mapping(batch),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="item-mapping.xlsx"'
        return response
