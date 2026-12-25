"""br_store: thin DRF views of the phone app (9.2, docs/modules/br_mobile.md). A requester needs core's right to make a
requisition; the store answers return requests with `br.store.receive`."""

from __future__ import annotations

import uuid
from typing import Any

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from core.common.api.pagination import PagePagination
from core.organizations.context import current_organization

from . import selectors_mobile, services_req, services_return_request
from .views import _actor, _Base

CREATE = selectors_mobile.CREATE


class AskReturnSerializer(serializers.Serializer[Any]):
    line_no = serializers.IntegerField(min_value=1)
    qty = serializers.CharField(max_length=30)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)
    client_key = serializers.CharField(required=False, allow_blank=True, max_length=40)


class AnswerReturnSerializer(serializers.Serializer[Any]):
    grade = serializers.CharField(required=False, allow_blank=True, max_length=20)
    comment = serializers.CharField(required=False, allow_blank=True, max_length=300)


class HomeView(_Base):
    required_permission = {"get": CREATE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        return Response(selectors_mobile.home(_actor(request), current_organization(request)))


class ItemsView(_Base):
    required_permission = {"get": CREATE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization, given = current_organization(request), request.query_params
        office = selectors_mobile.my_store(_actor(request), organization, given.get("office", ""))
        number = given.get("page", "1")
        page = min(max(int(number), 1), 500) if number.isascii() and number.isdigit() else 1
        return Response(
            selectors_mobile.items(organization, office, given.get("q", "")[:80], given.get("group", ""), page)
        )


class FormView(_Base):
    required_permission = {"get": CREATE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        office = selectors_mobile.my_store(_actor(request), organization, request.query_params.get("office", ""))
        return Response(selectors_mobile.form(_actor(request), organization, office))


class ReturnableView(_Base):
    required_permission = {"get": CREATE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        return Response({"results": selectors_mobile.returnable(_actor(request), current_organization(request))})


class AskReturnView(_Base):
    required_permission = {"post": CREATE}

    @extend_schema(request=AskReturnSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        body = AskReturnSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        v = body.validated_data
        made = services_return_request.ask(
            _actor(request),
            current_organization(request),
            pk,
            v["line_no"],
            v["qty"],
            v.get("reason", ""),
            v.get("client_key", ""),
        )
        return Response(selectors_mobile.return_request_row(made), status=201)


class ReturnRequestListView(_Base):
    required_permission = {"get": services_req.RECEIVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        rows = selectors_mobile.return_requests(
            _actor(request), current_organization(request), request.query_params.get("state", "")
        )
        paginator = PagePagination()
        page = paginator.paginate_queryset(rows, request)
        return paginator.get_paginated_response([selectors_mobile.return_request_row(x) for x in page or []])


class _AnswerReturn(_Base):
    required_permission = {"post": services_req.RECEIVE}

    @extend_schema(request=AnswerReturnSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        body = AnswerReturnSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        row = self.answer(request, pk, body.validated_data)
        return Response(selectors_mobile.return_request_row(row))

    def answer(self, request: Request, pk: uuid.UUID, body: dict[str, Any]) -> Any:
        raise NotImplementedError


class AcceptReturnView(_AnswerReturn):
    def answer(self, request: Request, pk: uuid.UUID, body: dict[str, Any]) -> Any:
        return services_return_request.accept(_actor(request), current_organization(request), pk, body.get("grade", ""))


class RefuseReturnView(_AnswerReturn):
    def answer(self, request: Request, pk: uuid.UUID, body: dict[str, Any]) -> Any:
        return services_return_request.refuse(
            _actor(request), current_organization(request), pk, body.get("comment", "")
        )
