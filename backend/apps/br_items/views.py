"""br_items: thin DRF views. Office-bound rows are read and written only inside the offices the caller reaches with the
permission the endpoint needs; an office outside it is a 404. Item-wide data (the profile, the default reorder level)
needs an organization-wide scope to change, like core's master data."""

from __future__ import annotations

import uuid
from typing import Any, cast

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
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

from . import selectors, services, services_import, services_master, services_opening
from . import services_cleanup as cleanup
from .serializers import (
    ClassificationWriteSerializer,
    CleanupBatchSerializer,
    CleanupGroupSerializer,
    CleanupGroupWriteSerializer,
    MasterCreateSerializer,
    MasterListSerializer,
    MasterRowSerializer,
    OfficeSettingSerializer,
    OfficeSettingWriteSerializer,
    OpeningLinesWriteSerializer,
    OpeningSendBackSerializer,
    ProfileSerializer,
    ProfileWriteSerializer,
    ReorderLevelSerializer,
    ReorderWriteSerializer,
    SimilarSerializer,
)

MANAGE = "br.items.manage"


def _number(params: Any, name: str, default: int, low: int, high: int) -> int:
    """A paging parameter: a number in range, else 400."""
    raw = params.get(name, "")
    if raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValidationFailed(
            f"{name} must be a number.", message_bn=f"{name} একটি সংখ্যা হতে হবে।",
            details=[{"field": name, "code": "invalid", "message": f"{name} must be a number."}],
        ) from None  # fmt: skip
    return min(max(value, low), high)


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
        page = _number(params, "page", 1, 1, 10**6)
        size = _number(params, "page_size", 25, 1, 100)
        total = rows.count()
        window = list(rows[(page - 1) * size : page * size])
        return Response(
            {
                "kpis": kpis,
                "count": total,
                "results": MasterRowSerializer(
                    instance=cast(Any, selectors.master_rows(organization, window)), many=True
                ).data,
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


class ItemClassificationView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"patch": MANAGE}

    @extend_schema(request=ClassificationWriteSerializer, responses=MasterRowSerializer)
    def patch(self, request: Request, item_id: uuid.UUID) -> Response:
        organization = current_organization(request)
        item = _item(request, item_id)
        _whole_organization(request, organization)
        serializer = ClassificationWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = services_master.reclassify(_actor(request), organization, item, dict(serializer.validated_data))
        fresh = selectors.item_of(organization, item.pk)
        assert fresh is not None
        return Response(MasterRowSerializer(selectors.master_rows(organization, [fresh])[0]).data)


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
        similar = selectors.similar_groups(batch)
        rows = [
            {
                **CleanupGroupSerializer(g).data,
                "variants": variants.get(g.pk, []),
                "similar": similar.get(g.name_bn, []),
            }
            for g in groups
        ]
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


# ---------------------------------------------------------------- opening stock (3.4)
def _opening_office(request: Request, key: str, permission: str | None) -> Office:
    """An office in the caller's reach for this permission (any BR permission when None); else 404."""
    office = org_selectors.office_qs(_actor(request), current_organization(request), permission).filter(key=key).first()
    if office is None or office.warehouse_id is None:
        raise NotFoundError()
    return office


class OpeningListView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        offices = _viewable_offices(_actor(request), organization)
        return Response(selectors.opening_overview(organization, offices))


class OpeningDetailView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, office_key: str) -> Response:
        office = _opening_office(request, office_key, None)
        user = _actor(request)
        if not _viewable_offices(user, current_organization(request)).filter(pk=office.pk).exists():
            raise NotFoundError()
        organization = current_organization(request)
        data = selectors.opening_detail(organization, office, user.pk)
        data["can_enter"] = _may(user, organization, services_opening.ENTER, office)
        data["can_approve"] = _may(user, organization, services_opening.APPROVE, office)
        return Response(data)


def _viewable_offices(user: User, organization: Organization) -> Any:
    """Offices whose opening stock the person may read: those where they enter or approve it (it carries rates)."""
    return org_selectors.office_qs(user, organization, services_opening.ENTER) | org_selectors.office_qs(
        user, organization, services_opening.APPROVE
    )


def _may(user: User, organization: Organization, permission: str, office: Office) -> bool:
    return org_selectors.office_qs(user, organization, permission).filter(pk=office.pk).exists()


class OpeningGridView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, office_key: str) -> Response:
        office = _opening_office(request, office_key, None)
        if not _viewable_offices(_actor(request), current_organization(request)).filter(pk=office.pk).exists():
            raise NotFoundError()
        params = request.query_params
        return Response(
            selectors.opening_grid(
                current_organization(request), office, q=params.get("q", ""), pool=params.get("pool", ""),
                page=_number(params, "page", 1, 1, 10**6), size=_number(params, "page_size", 25, 1, 100),
            )
        )  # fmt: skip


class OpeningLinesView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"put": services_opening.ENTER}

    @extend_schema(request=OpeningLinesWriteSerializer, responses={200: OpenApiTypes.OBJECT})
    def put(self, request: Request, office_key: str) -> Response:
        office = _opening_office(request, office_key, services_opening.ENTER)
        serializer = OpeningLinesWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rows = [dict(r) for r in serializer.validated_data["lines"]]
        return Response(services_opening.save_lines(_actor(request), current_organization(request), office, rows))


class OpeningSubmitView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": services_opening.ENTER}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, office_key: str) -> Response:
        office = _opening_office(request, office_key, services_opening.ENTER)
        organization = current_organization(request)
        services_opening.submit(_actor(request), organization, office)
        return Response(selectors.opening_detail(organization, office, _actor(request).pk))


class OpeningApproveView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": services_opening.APPROVE}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, office_key: str) -> Response:
        office = _opening_office(request, office_key, services_opening.APPROVE)
        organization = current_organization(request)
        services_opening.approve(_actor(request), organization, office)
        return Response(selectors.opening_detail(organization, office, _actor(request).pk))


class OpeningSendBackView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": services_opening.APPROVE}

    @extend_schema(request=OpeningSendBackSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, office_key: str) -> Response:
        office = _opening_office(request, office_key, services_opening.APPROVE)
        organization = current_organization(request)
        serializer = OpeningSendBackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services_opening.send_back(
            _actor(request), organization, office, str(serializer.validated_data.get("comment", ""))
        )
        return Response(selectors.opening_detail(organization, office, _actor(request).pk))


class OpeningTemplateView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": services_opening.ENTER}

    @extend_schema(responses={(200, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"): bytes})
    def get(self, request: Request, office_key: str) -> HttpResponse:
        office = _opening_office(request, office_key, services_opening.ENTER)
        content = services_opening.template_xlsx(current_organization(request), office)
        response = HttpResponse(
            content, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        response["Content-Disposition"] = f'attachment; filename="opening-{office.display_code}.xlsx"'
        return response


class OpeningImportView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": services_opening.ENTER}
    parser_classes = [MultiPartParser]

    @extend_schema(request={"multipart/form-data": OpenApiTypes.OBJECT}, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, office_key: str) -> Response:
        office = _opening_office(request, office_key, services_opening.ENTER)
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationFailed("A file is required.", message_bn="ফাইল আবশ্যক।")
        report = services_opening.import_xlsx(
            _actor(request), current_organization(request), office, upload.read(),
            save=request.query_params.get("check") != "1",
        )  # fmt: skip
        return Response(report)


class ItemImportTemplateView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": MANAGE}

    @extend_schema(responses={(200, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"): bytes})
    def get(self, request: Request) -> HttpResponse:
        response = HttpResponse(
            services_import.template_xlsx(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="items-template.xlsx"'
        return response


class ItemImportView(APIView):
    """The item master from Excel with the BR columns (D-BR-058). `?check=1` only checks."""

    permission_classes = [RequiresPermission]
    required_permission = {"post": MANAGE}
    parser_classes = [MultiPartParser]

    @extend_schema(request={"multipart/form-data": OpenApiTypes.OBJECT}, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationFailed("A file is required.", message_bn="ফাইল আবশ্যক।")
        report = services_import.import_xlsx(
            _actor(request), current_organization(request), upload.read(), save=request.query_params.get("check") != "1"
        )
        return Response(report)
