"""br_store: thin DRF views of the phone app (9.2, docs/modules/br_mobile.md). A requester needs core's right to make a
requisition; what comes back unused is answered like every other paper, under Approvals."""

from __future__ import annotations

import uuid
from typing import Any

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from core.organizations.context import current_organization

from . import selectors_mobile, selectors_req, services_return
from .models import BrReturn
from .views import _actor, _Base

CREATE = selectors_mobile.CREATE


class AskReturnSerializer(serializers.Serializer[Any]):
    line_no = serializers.IntegerField(min_value=1)
    qty = serializers.CharField(max_length=30)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)
    client_key = serializers.CharField(required=False, allow_blank=True, max_length=40)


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
        user, organization = _actor(request), current_organization(request)
        return Response(
            {
                "results": selectors_mobile.returnable(user, organization),
                "asked": selectors_mobile.my_returns(user, organization),
            }
        )


class AskReturnView(_Base):
    required_permission = {"post": CREATE}

    @extend_schema(request=AskReturnSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        body = AskReturnSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        v = body.validated_data
        organization = current_organization(request)
        made = services_return.return_line(
            _actor(request),
            organization,
            pk,
            v["line_no"],
            v["qty"],
            v.get("reason", ""),
            v.get("client_key", ""),
            own=True,
        )
        return Response(
            selectors_req.return_rows(organization, BrReturn.objects.filter(pk=made.pk), _actor(request))[0], status=201
        )
