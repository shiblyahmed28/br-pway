"""br_transfer: thin DRF views (docs/API.md). Reads need `br.stock.view` and show only the caller's offices."""

from __future__ import annotations

import uuid
from typing import Any, cast

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.br_org.api_permissions import RequiresAnyPermission
from apps.br_store.services_out import _invalid, _quantity, _uuid
from apps.inventory.models import StockGrade, StockPool
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Item
from core.accounts.models import User
from core.audit.context import client_info
from core.common.api.pagination import PagePagination
from core.common.exceptions import NotFoundError
from core.organizations.context import current_organization
from core.rbac.api.permissions import RequiresPermission

from . import selectors, services, services_arrival, services_send

VIEW = "br.stock.view"
ASK = (services.REQUEST_PERM, services.ORDER_PERM)  # which stores: `services.stores_to_ask_for`


def _actor(request: Request) -> User:
    return cast(User, request.user)


class _Base(APIView):
    permission_classes = [RequiresPermission]
    required_permission: dict[str, str] = {}


class RequestWrite(serializers.Serializer[Any]):
    office = serializers.CharField()
    reason = serializers.CharField(max_length=300)
    needed_by = serializers.DateField(required=False, allow_null=True)
    requisition_ref = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
    lines = serializers.ListField(child=serializers.DictField(), min_length=1, max_length=50)


class RejectWrite(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=300)


class OrderWrite(serializers.Serializer[Any]):
    request = serializers.UUIDField()
    source = serializers.CharField()  # type: ignore[assignment]
    lines = serializers.ListField(child=serializers.DictField(), min_length=1, max_length=50)
    order_text = serializers.CharField(required=False, allow_blank=True, default="")
    carrier = serializers.UUIDField(required=False, allow_null=True)
    inspection = serializers.BooleanField(required=False, default=False)


class ReadyWrite(serializers.Serializer[Any]):
    carrier = serializers.UUIDField(required=False, allow_null=True)


class DispatchWrite(serializers.Serializer[Any]):
    codes = serializers.DictField(required=False, default=dict)


class ReceiveWrite(serializers.Serializer[Any]):
    lines = serializers.ListField(child=serializers.DictField(), min_length=1, max_length=50)


class RecountWrite(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=300)
    lines = serializers.ListField(child=serializers.DictField(), required=False, max_length=50, default=list)


class TeamWrite(serializers.Serializer[Any]):
    team = serializers.ListField(child=serializers.UUIDField(), min_length=1, max_length=20)


class ReportWrite(serializers.Serializer[Any]):
    result = serializers.CharField()
    report = serializers.CharField()
    lines = serializers.ListField(child=serializers.DictField(), required=False, max_length=50, default=list)


def _page(request: Request, rows: Any, make: Any) -> Response:
    paginator = PagePagination()
    page: list[Any] | None = paginator.paginate_queryset(rows, request)
    return paginator.get_paginated_response([make(x) for x in page or []])


def _request(request: Request, organization: Any, pk: uuid.UUID) -> dict[str, Any]:
    found = selectors.request_or_404(_actor(request), organization, pk)
    return selectors.request_row(found, actor=_actor(request), detail=True)


class AskStoresView(_Base):
    """The stores the caller may ask for: the own ones, and those not live yet under an officer."""

    permission_classes = [RequiresAnyPermission]
    required_permission = {"get": ASK}  # type: ignore[dict-item]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        stores = services.stores_to_ask_for(_actor(request), current_organization(request))
        return Response([selectors.ask_store_row(o) for o in stores])


class RequestListView(_Base):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"get": VIEW, "post": ASK}  # type: ignore[dict-item]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        rows = selectors.requests_qs(_actor(request), current_organization(request)).order_by("-created_at")
        if status := request.query_params.get("status"):
            rows = rows.filter(status=status)
        if key := request.query_params.get("office"):
            rows = rows.filter(office__key=key)
        return _page(request, rows, lambda x: selectors.request_row(x, actor=_actor(request)))

    @extend_schema(request=RequestWrite, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        body = RequestWrite(data=request.data)
        body.is_valid(raise_exception=True)
        organization = current_organization(request)
        office = services.store_to_ask_for(_actor(request), organization, body.validated_data["office"])
        made = services.create_request(_actor(request), organization, office, body.validated_data)
        return Response(
            _request(request, organization, made.pk),
            status=201,
        )


class RequestDetailView(_Base):
    required_permission = {"get": VIEW}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        found = selectors.request_or_404(_actor(request), current_organization(request), pk)
        return Response(selectors.request_row(found, actor=_actor(request), detail=True))


class RequestRejectView(_Base):
    required_permission = {"post": services.ORDER_PERM}

    @extend_schema(request=RejectWrite, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        body = RejectWrite(data=request.data)
        body.is_valid(raise_exception=True)
        organization = current_organization(request)
        done = services.reject_request(_actor(request), organization, pk, body.validated_data["reason"])
        return Response(_request(request, organization, done.pk))


class RequestPassOnView(_Base):
    required_permission = {"post": services.ORDER_PERM}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        organization = current_organization(request)
        services.pass_on(_actor(request), organization, pk)
        return Response(_request(request, organization, pk))


class AvailabilityView(_Base):
    required_permission = {"get": services.ORDER_PERM}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        params = request.query_params
        item = (
            Item.objects.filter(organization=organization, pk=_uuid(params.get("item")), is_active=True)
            .select_related("base_uom")
            .first()
        )
        grade = StockGrade.objects.for_org(organization).filter(code=str(params.get("grade", "NEW")).upper()).first()
        if item is None or grade is None:
            raise _invalid("item", "Choose the item and its condition.", "আইটেম ও অবস্থা বেছে নিন।", "required")
        pool = (
            StockPool.objects.for_org(organization).filter(code=str(params.get("pool", "")).upper()).first()
            if params.get("pool")
            else None
        )
        try:
            qty = _quantity(item, params.get("qty") or "1", set(masterdata_selectors.ft_in_unit_codes(organization)))
        except ValueError:
            raise _invalid("qty", "Enter a quantity above zero.", "শূন্যের বেশি পরিমাণ লিখুন।", "qty") from None
        office = None
        if params.get("for_office"):
            office = services.asking_store(_actor(request), organization, params["for_office"])
            if office is None:
                raise NotFoundError()
        return Response(
            {
                "results": services.availability(_actor(request), organization, item, grade, qty, pool, office),
                "order_text_template": services.order_text_template(organization),
            }
        )


class OrderListView(_Base):
    required_permission = {"get": VIEW, "post": services.ORDER_PERM}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        rows = selectors.orders_qs(_actor(request), current_organization(request)).order_by("-created_at")
        if stage := request.query_params.get("stage"):
            rows = rows.filter(stage=stage)
        return _page(request, rows, selectors.order_row)

    @extend_schema(request=OrderWrite, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        body = OrderWrite(data=request.data)
        body.is_valid(raise_exception=True)
        organization = current_organization(request)
        data = dict(body.validated_data)
        made = services.order(_actor(request), organization, data.pop("request"), data)
        return Response(selectors.order_detail(_actor(request), organization, made.pk), status=201)


class OrderDetailView(_Base):
    required_permission = {"get": VIEW}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return Response(selectors.order_detail(_actor(request), current_organization(request), pk))


class _Step(_Base):
    """One POST step on an order: the service does the work, the answer is the order again."""

    perm = ""
    body: Any = None

    def step(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        raise NotImplementedError

    def __init_subclass__(cls, **kwargs: Any) -> None:
        # each step shows its own body in the API schema (the shared `post` cannot know it)
        super().__init_subclass__(**kwargs)
        plain = _Step.__dict__["post"]
        cls.post = extend_schema(request=cls.body, responses={200: OpenApiTypes.OBJECT})(  # type: ignore[method-assign]
            lambda self, request, pk: plain(self, request, pk)
        )

    def post(self, request: Request, pk: uuid.UUID) -> Response:
        organization = current_organization(request)
        data: dict[str, Any] = {}
        if self.body is not None:
            parsed = self.body(data=request.data)
            parsed.is_valid(raise_exception=True)
            data = dict(parsed.validated_data)
        self.step(request, organization, pk, data)
        return Response(selectors.order_detail(_actor(request), organization, pk))


class OrderReadyView(_Base):
    """The items are ready and the carrier is named: the code goes to the SSAE of the sending store."""

    required_permission = {"post": services.DISPATCH_PERM}

    @extend_schema(request=ReadyWrite, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        body = ReadyWrite(data=request.data)
        body.is_valid(raise_exception=True)
        organization, carrier = current_organization(request), body.validated_data.get("carrier")
        answer = services_send.request_otp(_actor(request), organization, pk, carrier, ip=client_info(request).ip)
        return Response({**answer, "order": selectors.order_detail(_actor(request), organization, pk)})


class OrderDispatchView(_Step):
    required_permission = {"post": services.DISPATCH_PERM}
    body = DispatchWrite

    def step(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services_send.dispatch(_actor(request), organization, pk, data["codes"])


class OrderDenyView(_Step):
    required_permission = {"post": services.INCHARGE_APPROVE}

    def step(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services_send.deny(_actor(request), organization, pk)


class OrderClosePaperView(_Step):
    required_permission = {"post": services.DISPATCH_PERM}

    def step(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services_send.close_with_paper(_actor(request), organization, pk)


class OrderReceiveView(_Step):
    required_permission = {"post": services.RECEIVE_PERM}
    body = ReceiveWrite

    def step(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services_arrival.receive(_actor(request), organization, pk, data)


class OrderRecountView(_Step):
    required_permission = {"post": services.RECEIVE_PERM}
    body = RecountWrite

    def step(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services_arrival.recount(_actor(request), organization, pk, data)


class OrderCancelView(_Step):
    required_permission = {"post": services.ORDER_PERM}

    def step(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services.cancel(_actor(request), organization, pk)


class InspectionTeamView(_Step):
    required_permission = {"post": services.INSPECT_PERM}
    body = TeamWrite

    def step(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services_arrival.assign_team(_actor(request), organization, pk, data["team"])


class InspectionReportView(_Step):
    required_permission = {"post": services.INSPECT_PERM}
    body = ReportWrite

    def step(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services_arrival.submit_report(_actor(request), organization, pk, data)


class InspectionApproveView(_Step):
    required_permission = {"post": services.INSPECT_APPROVE_PERM}

    def step(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services_arrival.approve_report(_actor(request), organization, pk)


class ItemsView(_Base):
    required_permission = {"get": VIEW}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        return Response(
            {
                "results": selectors.items_for(
                    current_organization(request),
                    request.query_params.get("q", ""),
                    request.query_params.getlist("id"),
                )
            }
        )


class PeopleView(_Base):
    required_permission = {"get": VIEW}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        key = request.query_params.get("office", "")
        return Response({"results": selectors.people_of(_actor(request), current_organization(request), key)})
