"""br_store: thin DRF views of unused items that come back (13.7, D-BR-134). The store reads and writes them with
`br.store.receive`; who wrote one corrects or withdraws it, on the phone too. The answer is given under Approvals."""

from __future__ import annotations

import uuid
from typing import Any

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from apps.br_org import selectors as org_selectors
from core.common.api.pagination import PagePagination
from core.organizations.context import current_organization

from . import selectors_req, services_return
from .models import BrReturn, ReturnStage
from .views import _actor, _Base


class IssueReturnSerializer(serializers.Serializer[Any]):
    item = serializers.UUIDField()
    qty = serializers.CharField(max_length=30)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)


class CorrectReturnSerializer(serializers.Serializer[Any]):
    qty = serializers.CharField(max_length=30)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)


def _one(request: Request, row: BrReturn, status: int = 200) -> Response:
    found = selectors_req.return_rows(
        current_organization(request), BrReturn.objects.filter(pk=row.pk), _actor(request)
    )
    return Response(found[0], status=status)


class DirectOutReturnView(_Base):
    """Unused items back from a direct stock out (D-BR-054)."""

    required_permission = {"post": services_return.RECEIVE}

    @extend_schema(request=IssueReturnSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        body = IssueReturnSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        v = body.validated_data
        made = services_return.return_issue(
            _actor(request), current_organization(request), pk, v["item"], v["qty"], v.get("reason", "")
        )
        return _one(request, made, 201)


class ReturnListView(_Base):
    """What comes back to the stores the person works in, newest first; `?stage=` picks one stage."""

    required_permission = {"get": services_return.RECEIVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        user, organization = _actor(request), current_organization(request)
        offices = org_selectors.office_qs(user, organization, services_return.RECEIVE)
        rows = BrReturn.objects.filter(organization=organization, office__in=offices)
        if (stage := request.query_params.get("stage", "")) in ReturnStage.values:
            rows = rows.filter(stage=stage)
        paginator = PagePagination()
        page = paginator.paginate_queryset(rows.order_by("-created_at").values_list("pk", flat=True), request)
        shown = selectors_req.return_rows(organization, rows.filter(pk__in=list(page or [])), user)
        return paginator.get_paginated_response(shown[::-1])


class ReturnSubmitView(_Base):
    """The writer corrects one that was sent back."""

    required_permission = {"post": services_return.ASK}

    @extend_schema(request=CorrectReturnSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        body = CorrectReturnSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        v = body.validated_data
        organization = current_organization(request)
        return _one(request, services_return.correct(_actor(request), organization, pk, v["qty"], v.get("reason", "")))


class ReturnCancelView(_Base):
    required_permission = {"post": services_return.ASK}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        return _one(request, services_return.cancel(_actor(request), current_organization(request), pk))
