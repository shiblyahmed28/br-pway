"""br_store: thin DRF views of the direct stock out (4.2, permission `br.store.issue`). The store comes from the
document or the body's office key and must be in the caller's reach (404 when it is not); no id from the browser is
trusted."""

from __future__ import annotations

import uuid
from typing import Any, cast

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from apps.br_comms import otp as otp_service
from apps.br_org import selectors as org_selectors
from apps.br_org.rules import setting
from core.audit.context import client_info
from core.common.api.pagination import PagePagination
from core.common.exceptions import NotFoundError
from core.organizations.context import current_organization
from core.rbac.api.permissions import ANY_MEMBER

from . import selectors, services_dates, services_drafts, services_out, services_req
from .models import BrIssueInfo, IssueStage
from .selectors_reverse import with_reversals
from .views import _actor, _Base

ISSUE = services_out.ISSUE


class DirectOutWriteSerializer(serializers.Serializer[Any]):
    office = serializers.CharField(required=False)
    receiver = serializers.DictField(required=False)
    work = serializers.DictField(required=False)
    request_via = serializers.CharField(required=False)
    real_date = serializers.CharField(required=False, allow_blank=True)
    late_reason = serializers.CharField(required=False, allow_blank=True, max_length=300)
    lines = serializers.ListField(child=serializers.DictField(), required=False)


class ConfirmSerializer(serializers.Serializer[Any]):
    codes = serializers.DictField(child=serializers.DictField(), required=False)


def _info(request: Request, pk: uuid.UUID) -> BrIssueInfo:
    organization = current_organization(request)
    offices = org_selectors.office_qs(_actor(request), organization, ISSUE)
    info = selectors.direct_outs(organization, offices).filter(document_id=pk).first()
    if info is None:
        raise NotFoundError()
    return cast(BrIssueInfo, info)


def _answer(request: Request, pk: uuid.UUID, status: int = 200) -> Response:
    organization = current_organization(request)
    info = BrIssueInfo.objects.select_related("document", "office", "employee", "work_type", "split_parent").get(
        organization=organization, document_id=pk
    )
    return Response(selectors.direct_out_detail(organization, info), status=status)


class DirectOutListView(_Base):
    required_permission = {"get": ISSUE, "post": ISSUE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        offices = org_selectors.office_qs(_actor(request), organization, ISSUE)
        stages = [x for x in request.query_params.get("stage", "").split(",") if x in IssueStage.values]
        rows = selectors.direct_outs(organization, offices, stages).order_by("-created_at")
        if key := request.query_params.get("office"):
            rows = rows.filter(office__key=key)
        rows = selectors.filter_direct_outs(
            rows,
            q=request.query_params.get("q", ""),
            day_from=request.query_params.get("from", ""),
            day_to=request.query_params.get("to", ""),
        )
        paginator = PagePagination()
        page = paginator.paginate_queryset(rows, request)
        found = [selectors.direct_out_row(x) for x in page or []]
        return paginator.get_paginated_response(with_reversals(organization, "direct_out", found))

    @extend_schema(request=DirectOutWriteSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        body = DirectOutWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        office = (
            org_selectors.office_qs(_actor(request), organization, ISSUE)
            .filter(key=body.validated_data.get("office", ""))
            .first()
        )
        if office is None or office.warehouse_id is None:
            raise NotFoundError()
        document = services_out.create_direct_out(_actor(request), organization, office, body.validated_data)
        return _answer(request, document.pk, 201)


def _store_in_reach(request: Request) -> Any:
    organization = current_organization(request)
    office = (
        org_selectors.office_qs(_actor(request), organization, ISSUE)
        .filter(key=request.query_params.get("office", ""))
        .first()
    )
    if office is None or office.warehouse_id is None:
        raise NotFoundError()
    return organization, office


class DirectOutStoresView(_Base):
    """The stores (with a warehouse) the caller may issue from."""

    required_permission = {"get": ISSUE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        offices = (
            org_selectors.office_qs(_actor(request), organization, ISSUE)
            .filter(warehouse__isnull=False)
            .order_by("key")
        )
        return Response([{"key": o.key, "name_bn": o.name_bn, "name_en": o.name_en} for o in offices])


class DirectOutLookupView(_Base):
    """What the wizard needs for one store: its work types, gangs with members, other people."""

    required_permission = {"get": ISSUE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization, office = _store_in_reach(request)
        return Response(
            {
                **selectors.receiver_lookup(organization, office),
                "work_types": [w for w in selectors.work_types(organization) if w["is_active"]],
                "approval": str(setting(services_out.APPROVAL_RULE, office)),
                "in_charge": _actor(request) in services_out.in_charge(office),
                "late_reason_days": services_dates.late_days(office),
                "otp_required": otp_service.enabled("DIRECT_OUT"),
            }
        )


class DirectOutStockView(_Base):
    """Items with what can be issued now at the store; `q` searches code and both names."""

    required_permission = {"get": ISSUE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization, office = _store_in_reach(request)
        return Response(selectors.stock_lookup(organization, office, request.query_params.get("q", "")[:60]))


class DirectOutDetailView(_Base):
    required_permission = {"get": ISSUE, "patch": ISSUE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        _info(request, pk)
        return _answer(request, pk)

    @extend_schema(request=DirectOutWriteSerializer, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request: Request, pk: uuid.UUID) -> Response:
        _info(request, pk)
        body = DirectOutWriteSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        services_out.update_direct_out(_actor(request), current_organization(request), pk, body.validated_data)
        return _answer(request, pk)


class _Step(_Base):
    required_permission = {"post": ISSUE}

    def run(self, request: Request, pk: uuid.UUID) -> Any:
        raise NotImplementedError

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _info(request, pk)
        self.run(request, pk)
        return _answer(request, pk)


class DirectOutSubmitView(_Step):
    def run(self, request: Request, pk: uuid.UUID) -> None:
        services_out.submit(_actor(request), current_organization(request), pk)


class DirectOutCancelView(_Step):
    def run(self, request: Request, pk: uuid.UUID) -> None:
        services_out.cancel(_actor(request), current_organization(request), pk)


class DirectOutDenyView(_Step):
    """The In-Charge answers "not my instruction"; the service checks that it is them."""

    required_permission = {"post": services_out.INCHARGE_APPROVE}

    def run(self, request: Request, pk: uuid.UUID) -> None:
        services_out.deny(_actor(request), current_organization(request), pk)


class DirectOutOtpView(_Base):
    required_permission = {"post": ISSUE}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _info(request, pk)
        return Response(
            services_out.request_otp(_actor(request), current_organization(request), pk, ip=client_info(request).ip)
        )


class DirectOutConfirmView(_Base):
    required_permission = {"post": ISSUE}

    @extend_schema(request=ConfirmSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _info(request, pk)
        body = ConfirmSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        services_out.confirm(_actor(request), current_organization(request), pk, body.validated_data.get("codes"))
        return _answer(request, pk)


class IssueReturnSerializer(serializers.Serializer[Any]):
    item = serializers.UUIDField()
    qty = serializers.CharField()
    grade = serializers.CharField()
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)


class DirectOutReturnView(_Base):
    """Unused material back from a direct stock out (D-BR-054)."""

    required_permission = {"post": services_req.RECEIVE}

    @extend_schema(request=IssueReturnSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        body = IssueReturnSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        v = body.validated_data
        made = services_req.create_issue_return(
            _actor(request), current_organization(request), pk, v["item"], v["qty"], v["grade"], v.get("reason", "")
        )
        return Response({"id": str(made.pk), "qty": str(made.qty), "grade": made.grade.code}, status=201)


class FormDraftView(_Base):
    """The caller's own unsent form (D-BR-059): read, replace, drop."""

    required_permission = {"get": ANY_MEMBER, "put": ANY_MEMBER, "delete": ANY_MEMBER}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, key: str) -> Response:
        found = services_drafts.get(_actor(request), current_organization(request), key)
        return Response(found or {"data": None, "saved_at": None})

    @extend_schema(request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT})
    def put(self, request: Request, key: str) -> Response:
        data = request.data.get("data") if isinstance(request.data, dict) else None  # a list has no `data`: refused
        return Response(services_drafts.put(_actor(request), current_organization(request), key, data))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, key: str) -> Response:
        services_drafts.delete(_actor(request), current_organization(request), key)
        return Response(status=204)
