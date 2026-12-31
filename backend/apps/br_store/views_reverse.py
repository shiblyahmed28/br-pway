"""br_store: thin DRF views of the reversals (13.1). `br.reversal.ask`; a store out of the caller's reach is a 404. The
approver answers in the approvals inbox."""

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
from core.common.exceptions import NotFoundError
from core.organizations.context import current_organization

from . import selectors_reverse, services_reverse
from .models import ReversalRequest, ReversalStage
from .views import _actor, _Base

ASK = services_reverse.ASK


class ReversalSerializer(serializers.Serializer[Any]):
    kind = serializers.ChoiceField(choices=sorted(services_reverse.KINDS))
    paper = serializers.UUIDField()
    reason = serializers.CharField(max_length=300)


class ReversalReasonSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=300)


def _offices(request: Request) -> Any:
    return org_selectors.office_qs(_actor(request), current_organization(request), ASK)


def _one(request: Request, pk: uuid.UUID) -> ReversalRequest:
    found = selectors_reverse.reversals(current_organization(request), _offices(request)).filter(pk=pk).first()
    if found is None:
        raise NotFoundError()
    return found


def _answer(request: Request, pk: uuid.UUID, status: int = 200) -> Response:
    return Response(selectors_reverse.row(_one(request, pk), _actor(request)), status=status)


class ReversalListView(_Base):
    required_permission = {"get": ASK, "post": ASK}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        stage = request.query_params.get("stage", "")
        rows = selectors_reverse.reversals(
            current_organization(request),
            _offices(request),
            stage=stage if stage in ReversalStage.values else "",
            office=request.query_params.get("office", ""),
        )
        paginator = PagePagination()
        page: list[Any] | None = paginator.paginate_queryset(rows, request)
        user = _actor(request)
        return paginator.get_paginated_response([selectors_reverse.row(x, user) for x in page or []])

    @extend_schema(request=ReversalSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        body = ReversalSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        made = services_reverse.ask(
            _actor(request),
            current_organization(request),
            _offices(request),
            data["kind"],
            data["paper"],
            data["reason"],
        )
        return _answer(request, made.pk, 201)


class ReversalDetailView(_Base):
    required_permission = {"get": ASK}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return _answer(request, pk)


class ReversalSubmitView(_Base):
    required_permission = {"post": ASK}

    @extend_schema(request=ReversalReasonSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _one(request, pk)
        body = ReversalReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        services_reverse.send_again(_actor(request), current_organization(request), pk, body.validated_data["reason"])
        return _answer(request, pk)


class ReversalCancelView(_Base):
    required_permission = {"post": ASK}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _one(request, pk)
        services_reverse.cancel(_actor(request), current_organization(request), pk)
        return _answer(request, pk)
