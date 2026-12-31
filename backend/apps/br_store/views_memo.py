"""br_store: thin DRF views of the memo numbers (14.1). Setting them is the Admin's; the register shows each person the
stores under their own office."""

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
from apps.br_org.services_settings import ensure_admin
from core.common.api.pagination import PagePagination
from core.organizations.context import current_organization

from . import selectors_memo, services_memo
from .views import MANAGE, _actor, _Base, _store
from .views_limits import XLSX

VIEW = selectors_memo.VIEW


class MemoWriteSerializer(serializers.Serializer[dict[str, object]]):
    office = serializers.CharField(max_length=100)
    kind = serializers.CharField(max_length=20)
    digits = serializers.IntegerField()
    parts = serializers.DictField(child=serializers.CharField(max_length=10, allow_blank=True))
    valid_from = serializers.DateField()
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True)


class MemoRemoveSerializer(serializers.Serializer[dict[str, object]]):
    reason = serializers.CharField(max_length=300)


class MemoNumbersView(_Base):
    """The memo numbers of every store. `POST ?check=1` only answers with the preview."""

    required_permission = {"get": MANAGE, "post": MANAGE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        return Response(
            selectors_memo.overview(organization, org_selectors.office_qs(_actor(request), organization, MANAGE))
        )

    @extend_schema(request=MemoWriteSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        body = MemoWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data: dict[str, Any] = dict(body.validated_data)
        office = _store(request, organization, str(data.pop("office")))
        if request.query_params.get("check") == "1":
            return Response(services_memo.preview(organization, office, data))
        row = services_memo.save_number(_actor(request), organization, office, data)
        return Response({"id": str(row.pk), "text": row.file.text}, status=201)


class MemoNumberView(_Base):
    required_permission = {"delete": MANAGE}

    @extend_schema(request=MemoRemoveSerializer, responses={204: None})
    def delete(self, request: Request, pk: uuid.UUID) -> Response:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        body = MemoRemoveSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        services_memo.remove_number(_actor(request), organization, pk, body.validated_data["reason"])
        return Response(status=204)


class MemoRegisterView(_Base):
    """Every number that was given: `?office=&kind=&state=&year=&q=`."""

    required_permission = {"get": VIEW}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        rows = selectors_memo.register(_actor(request), current_organization(request), request.query_params)
        paginator = PagePagination()
        page = paginator.paginate_queryset(rows, request)
        return paginator.get_paginated_response([selectors_memo.register_row(x) for x in page or []])


class MemoRegisterExcelView(_Base):
    required_permission = {"get": VIEW}

    @extend_schema(responses={(200, XLSX): bytes})
    def get(self, request: Request) -> HttpResponse:
        rows = selectors_memo.register(_actor(request), current_organization(request), request.query_params)
        response = HttpResponse(selectors_memo.register_xlsx(rows), content_type=XLSX)
        response["Content-Disposition"] = 'attachment; filename="memo-register.xlsx"'
        return response
