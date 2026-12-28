"""br_store: thin DRF views of stock in (4.4, permission `br.store.receive`; closing a recovery needs
`br.store.approve`). The store comes from the document or the office key and must be in the caller's reach (404 when
it is not). Papers are attached through core's files API with owner type `br_store.stockin`."""

from __future__ import annotations

import uuid
from typing import Any, cast

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from apps.br_org import selectors as org_selectors
from core.common.api.pagination import PagePagination
from core.common.exceptions import NotFoundError
from core.organizations.context import current_organization

from . import selectors, services_in
from .models import BrReceiptInfo, ReceiptStage
from .selectors_reverse import with_reversals
from .views import _actor, _Base

RECEIVE = services_in.RECEIVE


class ReceiptWriteSerializer(serializers.Serializer[Any]):
    office = serializers.CharField(required=False)
    kind = serializers.CharField(required=False)
    header = serializers.DictField(required=False)
    lines = serializers.ListField(child=serializers.DictField(), required=False)


class CloseSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=200)


def _info(request: Request, pk: uuid.UUID) -> BrReceiptInfo:
    organization = current_organization(request)
    offices = org_selectors.office_qs(_actor(request), organization, RECEIVE)
    info = selectors.receipts(organization, offices).filter(document_id=pk).first()
    if info is None:
        raise NotFoundError()
    return cast(BrReceiptInfo, info)


def _answer(request: Request, pk: uuid.UUID, status: int = 200) -> Response:
    organization = current_organization(request)
    info = BrReceiptInfo.objects.select_related("document", "office", "source_batch", "issue").get(
        organization=organization, document_id=pk
    )
    return Response(selectors.receipt_detail(organization, info), status=status)


def _store(request: Request, key: str) -> Any:
    organization = current_organization(request)
    office = org_selectors.office_qs(_actor(request), organization, RECEIVE).filter(key=key).first()
    if office is None or office.warehouse_id is None:
        raise NotFoundError()
    return organization, office


class StockInListView(_Base):
    required_permission = {"get": RECEIVE, "post": RECEIVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        offices = org_selectors.office_qs(_actor(request), organization, RECEIVE)
        stage = request.query_params.get("stage")
        rows = selectors.receipts(organization, offices, stage if stage in ReceiptStage.values else None).order_by(
            "-created_at"
        )
        if key := request.query_params.get("office"):
            rows = rows.filter(office__key=key)
        paginator = PagePagination()
        page = paginator.paginate_queryset(rows, request)
        found = [selectors.receipt_row(x) for x in page or []]
        return paginator.get_paginated_response(with_reversals(organization, "stock_in", found))

    @extend_schema(request=ReceiptWriteSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        body = ReceiptWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        organization, office = _store(request, body.validated_data.get("office", ""))
        document = services_in.create_stock_in(_actor(request), organization, office, body.validated_data)
        return _answer(request, document.pk, 201)


class StockInStoresView(_Base):
    """The stores (with a warehouse) the caller may receive into: a role that receives but never issues sees them."""

    required_permission = {"get": RECEIVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        offices = (
            org_selectors.office_qs(_actor(request), organization, RECEIVE)
            .filter(warehouse__isnull=False)
            .order_by("key")
        )
        return Response([{"key": o.key, "name_bn": o.name_bn, "name_en": o.name_en} for o in offices])


class StockInLookupView(_Base):
    required_permission = {"get": RECEIVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization, office = _store(request, request.query_params.get("office", ""))
        needs = services_in.waits_for_incharge(_actor(request), organization, office)
        return Response({**selectors.stock_in_lookup(organization, office), "needs_incharge": needs})


class StockInItemsView(_Base):
    required_permission = {"get": RECEIVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization, office = _store(request, request.query_params.get("office", ""))
        return Response(selectors.receivable_items(organization, office, request.query_params.get("q", "")))


class BatchSerializer(serializers.Serializer[Any]):
    title_bn = serializers.CharField(required=False, allow_blank=True, max_length=200)
    reference_no = serializers.CharField(required=False, allow_blank=True, max_length=80)
    date = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class SourceBatchListView(_Base):
    """The projects, contracts and sections that material came from, of one store."""

    required_permission = {"get": RECEIVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization, office = _store(request, request.query_params.get("office", ""))
        return Response({"results": selectors.source_batches(organization, office)})


class SourceBatchView(_Base):
    required_permission = {"patch": RECEIVE}

    @extend_schema(request=BatchSerializer, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request: Request, pk: uuid.UUID) -> Response:
        organization = current_organization(request)
        body = BatchSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        offices = org_selectors.office_qs(_actor(request), organization, RECEIVE)
        batch = services_in.update_batch(_actor(request), organization, offices, pk, body.validated_data)
        return Response(selectors.batch_dict(batch))


class StockInDetailView(_Base):
    required_permission = {"get": RECEIVE, "patch": RECEIVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        _info(request, pk)
        return _answer(request, pk)

    @extend_schema(request=ReceiptWriteSerializer, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request: Request, pk: uuid.UUID) -> Response:
        _info(request, pk)
        body = ReceiptWriteSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        services_in.update_stock_in(_actor(request), current_organization(request), pk, body.validated_data)
        return _answer(request, pk)


class _Step(_Base):
    required_permission = {"post": RECEIVE}

    def run(self, request: Request, pk: uuid.UUID) -> None:
        raise NotImplementedError

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _info(request, pk)
        self.run(request, pk)
        return _answer(request, pk)


class StockInSubmitView(_Step):
    def run(self, request: Request, pk: uuid.UUID) -> None:
        services_in.submit(_actor(request), current_organization(request), pk)


class StockInCancelView(_Step):
    def run(self, request: Request, pk: uuid.UUID) -> None:
        services_in.cancel(_actor(request), current_organization(request), pk)


class CloseRecoveryView(_Base):
    """The Store In-Charge closes the "recovery due" badge of a posted direct out."""

    required_permission = {"post": "br.store.approve"}

    @extend_schema(request=CloseSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        organization = current_organization(request)
        offices = org_selectors.office_qs(_actor(request), organization, "br.store.approve")
        if not selectors.direct_outs(organization, offices).filter(document_id=pk).exists():
            raise NotFoundError()
        body = CloseSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        info = services_in.close_recovery(_actor(request), organization, pk, body.validated_data.get("reason", ""))
        return Response({"id": str(pk), "recovery": selectors.recovery_dict(info)})
