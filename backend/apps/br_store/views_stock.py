# ruff: noqa: E501
"""br_store: thin DRF views of the current stock and the approvals inbox (4.8)."""

from __future__ import annotations

import uuid
from typing import Any

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from core.common.api.pagination import PagePagination
from core.organizations.context import current_organization
from core.rbac.api.permissions import ANY_MEMBER

from . import selectors_inbox, selectors_stock, selectors_waiting, services_req, stock_export
from .views import _actor, _Base

VIEW = selectors_stock.PERMISSION


def _flag(request: Request, name: str) -> bool:
    return request.query_params.get(name, "").lower() in ("1", "true", "yes")


def _filters(request: Request) -> selectors_stock.StockFilters:
    q = request.query_params
    return selectors_stock.StockFilters(
        offices=[x for x in q.getlist("office") if x], pool=q.get("pool", ""), grade=q.get("grade", ""), gauge=q.get("gauge", ""),
        below_reorder=_flag(request, "below_reorder"), out_of_stock=_flag(request, "out_of_stock"), q=q.get("q", ""),
    )  # fmt: skip


class StockView(_Base):
    required_permission = {"get": VIEW}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        rows = selectors_stock.stock_view(_actor(request), organization, _filters(request))
        paginator = PagePagination()
        page: list[Any] | None = paginator.paginate_queryset(rows, request)
        response = paginator.get_paginated_response(page or [])
        response.data["totals"] = selectors_stock.totals(rows)
        response.data["offices"] = [
            {"key": o.key, "name_bn": o.name_bn, "name_en": o.name_en} for o in selectors_stock.stores_in_reach(_actor(request), organization).order_by("key")
        ]  # fmt: skip
        from apps.inventory.models import StockGrade, StockPool

        def dims(model: Any) -> list[dict[str, str]]:  # the filter choices come from the master data
            return [
                {"code": d.code, "name_bn": d.name_bn or d.name_en, "name_en": d.name_en}
                for d in model.objects.for_org(organization).filter(is_active=True)
            ]

        response.data["pools"] = dims(StockPool)
        response.data["grades"] = dims(StockGrade)
        return response


class StockExportView(_Base):
    required_permission = {"get": VIEW}

    @extend_schema(responses={(200, "application/octet-stream"): OpenApiTypes.BINARY})
    def get(self, request: Request) -> HttpResponse:
        rows = selectors_stock.stock_view(_actor(request), current_organization(request), _filters(request))
        if request.query_params.get("fmt") == "pdf":
            return HttpResponse(
                stock_export.pdf(rows),
                content_type="application/pdf",
                headers={"Content-Disposition": 'attachment; filename="stock.pdf"'},
            )
        return HttpResponse(
            stock_export.xlsx(rows), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="stock.xlsx"'},
        )  # fmt: skip


class InboxView(_Base):
    required_permission = {"get": ANY_MEMBER}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        rows = selectors_inbox.inbox(
            _actor(request), current_organization(request), document_type=request.query_params.get("type", "")
        )
        paginator = PagePagination()
        page: list[Any] | None = paginator.paginate_queryset(rows, request)
        response = paginator.get_paginated_response(page or [])
        counts: dict[str, int] = {}
        for row in selectors_inbox.inbox(_actor(request), current_organization(request)):
            counts[row["type"]] = counts.get(row["type"], 0) + 1
        response.data["counts"] = counts
        return response


class InboxDetailView(_Base):
    required_permission = {"get": ANY_MEMBER}  # answered only for the people the document waits for

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return Response(selectors_waiting.waiting(_actor(request), current_organization(request), pk))


class ActSerializer(serializers.Serializer[Any]):
    action = serializers.ChoiceField(choices=["APPROVE", "REJECT", "RETURN"])
    comment = serializers.CharField(required=False, allow_blank=True, max_length=500)


class InboxActView(_Base):
    required_permission = {"post": ANY_MEMBER}

    @extend_schema(request=ActSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        body = ActSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        organization = current_organization(request)
        done = services_req.answer_from_inbox(
            _actor(request), organization, pk, body.validated_data["action"], body.validated_data.get("comment", "")
        )
        return Response({"id": str(done.pk), "status": done.status})
