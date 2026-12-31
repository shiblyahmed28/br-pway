# ruff: noqa: E501
"""br_store: thin DRF views of the physical audit (4.7). `br.audit.run`; an office out of the caller's reach is a 404."""

from __future__ import annotations

import uuid
from typing import Any

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from apps.br_org import selectors as org_selectors
from core.common.api.pagination import PagePagination
from core.common.exceptions import NotFoundError
from core.organizations.context import current_organization

from . import audit_print, services_audit
from .models import AuditSheet
from .selectors_reverse import with_reversals
from .views import _actor, _Base

RUN = services_audit.RUN_PERM


class StartSerializer(serializers.Serializer[Any]):
    office = serializers.CharField()
    pool = serializers.CharField(required=False, allow_blank=True)
    team = serializers.CharField(required=False, allow_blank=True, max_length=300)


class CountRow(serializers.Serializer[Any]):
    line = serializers.CharField(required=False)
    item = serializers.CharField(required=False)
    pool = serializers.CharField(required=False)
    grade = serializers.CharField(required=False)
    counted = serializers.CharField(allow_blank=True, allow_null=True, required=False)
    reason = serializers.CharField(allow_blank=True, required=False, max_length=300)


class CountsSerializer(serializers.Serializer[Any]):
    lines = CountRow(many=True)


def _head(sheet: AuditSheet) -> dict[str, Any]:
    return {
        "id": str(sheet.pk), "ref_no": sheet.ref_no, "office": sheet.office.key, "pool": sheet.pool.code if sheet.pool else "",
        "team": sheet.team_bn, "stage": sheet.stage, "started_at": sheet.started_at, "submitted_at": sheet.submitted_at, "note": sheet.note, "released": sheet.released, "adjusted": sheet.adjustment_id is not None,
        "lines_count": sheet.lines.count(), "difference_count": len(services_audit.differences(sheet)),
    }  # fmt: skip


def _detail(request: Request, sheet: AuditSheet) -> dict[str, Any]:
    moved = services_audit.moved(current_organization(request), sheet)
    lines = []
    for x in sheet.lines.select_related("item", "pool", "grade").order_by("pool__code", "item__code"):
        gap = None if x.counted_qty is None else x.counted_qty - x.system_qty
        lines.append(
            {
                "id": str(x.pk), "item": str(x.item_id), "item_code": x.item.code, "item_name_bn": x.item.name_bn, "item_name_en": x.item.name_en,
                "pool": x.pool.code, "grade": x.grade.code, "system": x.system_qty, "counted": x.counted_qty, "difference": gap,
                "reason": x.reason_bn, "moved": x.pk in moved, "current": moved.get(x.pk),
            }
        )  # fmt: skip
    head = with_reversals(sheet.organization, "count", [_head(sheet)])[0]
    return {**head, "moved_count": len(moved), "lines": lines}


def _one(request: Request, pk: uuid.UUID) -> AuditSheet:
    organization = current_organization(request)
    offices = org_selectors.office_qs(_actor(request), organization, RUN)
    found = (
        AuditSheet.objects.filter(organization=organization, office__in=offices, pk=pk)
        .select_related("office", "pool")
        .first()
    )
    if found is None:
        raise NotFoundError()
    return found


class AuditListView(_Base):
    required_permission = {"get": RUN, "post": RUN}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        offices = org_selectors.office_qs(_actor(request), organization, RUN)
        rows = (
            AuditSheet.objects.filter(organization=organization, office__in=offices)
            .select_related("office", "pool")
            .order_by("-started_at")
        )
        if stage := request.query_params.get("stage"):
            rows = rows.filter(stage=stage)
        paginator = PagePagination()
        page: list[Any] | None = paginator.paginate_queryset(rows, request)
        return paginator.get_paginated_response(with_reversals(organization, "count", [_head(x) for x in page or []]))

    @extend_schema(request=StartSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        body = StartSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        organization = current_organization(request)
        office = (
            org_selectors.office_qs(_actor(request), organization, RUN)
            .filter(key=body.validated_data["office"])
            .first()
        )
        if office is None or office.warehouse_id is None:
            raise NotFoundError()
        made = services_audit.start(_actor(request), organization, office, body.validated_data)
        return Response(_detail(request, _one(request, made.pk)), status=201)


class AuditDetailView(_Base):
    required_permission = {"get": RUN}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return Response(_detail(request, _one(request, pk)))


class AuditCountsView(_Base):
    required_permission = {"post": RUN}

    @extend_schema(request=CountsSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _one(request, pk)
        body = CountsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        services_audit.enter_counts(_actor(request), current_organization(request), pk, body.validated_data["lines"])
        return Response(_detail(request, _one(request, pk)))


class AuditSubmitView(_Base):
    required_permission = {"post": RUN}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _one(request, pk)
        services_audit.submit(_actor(request), current_organization(request), pk)
        return Response(_detail(request, _one(request, pk)))


class AuditCancelView(_Base):
    required_permission = {"post": RUN}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _one(request, pk)
        services_audit.cancel(_actor(request), current_organization(request), pk)
        return Response(_detail(request, _one(request, pk)))


class AuditSheetPdfView(_Base):
    required_permission = {"get": RUN}

    @extend_schema(responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    def get(self, request: Request, pk: uuid.UUID) -> HttpResponse:
        sheet = _one(request, pk)
        response = HttpResponse(audit_print.pdf(sheet), content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{sheet.ref_no.replace("/", "-")}.pdf"'
        return response
