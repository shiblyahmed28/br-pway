"""Requisitions and entitlement rules (9.3). Thin: `services/requisitions.py`, `services/entitlements.py`."""

from __future__ import annotations

import uuid
from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.common.idempotency import idempotent
from core.organizations.api.views import OrgScopedViewSet

from .. import selectors
from ..models import EntitlementRule, Requisition
from ..services import entitlements, requisitions
from . import serializers as s

VIEW = "workflow.requisition.view"
CREATE = requisitions.CREATE
HEADER = ("priority", "required_by", "purpose", "remarks", "org_unit", "warehouse")


def _lines(rows: Any) -> list[requisitions.AskedLine]:
    return [requisitions.AskedLine(x["item"], x["qty"], x.get("uom"), x.get("purpose", "")) for x in rows]


class RequisitionViewSet(OrgScopedViewSet):
    serializer_class = s.RequisitionSerializer
    queryset = Requisition.objects.none()
    filter_fields = ("state", "warehouse", "priority")
    search_fields = ("number", "purpose")
    ordering_fields = ("number", "required_by", "created_at")
    required_permission = {
        "list": VIEW, "retrieve": VIEW, "create": CREATE, "partial_update": CREATE, "submit": CREATE, "cancel": CREATE,
    }  # fmt: skip

    def _actor(self) -> User:
        return cast(User, self.request.user)

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):
            return Requisition.objects.none()
        rows = selectors.requisitions(self._actor(), self.organization())
        if self.request.query_params.get("mine") == "true":
            rows = rows.filter(requester=self._actor())
        return rows.order_by("-id")

    def _respond(self, pk: uuid.UUID, code: int = status.HTTP_200_OK) -> Response:
        requisition = selectors.requisitions(self._actor(), self.organization()).filter(pk=pk).first()
        if requisition is None:
            raise NotFoundError()
        data = s.RequisitionDetailSerializer(requisition, context=self.get_serializer_context()).data
        response = Response(data, status=code)
        response["ETag"] = requisition.etag
        return response

    def list(self, request: Request) -> Response:
        page = self.paginate_queryset(self.filter_queryset(self.get_queryset()))
        return self.get_paginated_response(s.RequisitionSerializer(page, many=True).data)

    @extend_schema(responses=s.RequisitionDetailSerializer)
    def retrieve(self, request: Request, pk: uuid.UUID) -> Response:
        return self._respond(pk)

    @extend_schema(request=s.RequisitionInputSerializer, responses={201: s.RequisitionDetailSerializer})
    @idempotent
    def create(self, request: Request) -> Response:
        data = s.RequisitionInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        requisition = requisitions.create(
            self._actor(), self.organization(), values["warehouse"],
            {k: values[k] for k in HEADER if k in values and k != "warehouse"}, _lines(values["lines"]),
        )  # fmt: skip
        return self._respond(requisition.pk, status.HTTP_201_CREATED)

    @extend_schema(request=s.RequisitionInputSerializer, responses=s.RequisitionDetailSerializer)
    @idempotent
    def partial_update(self, request: Request, pk: uuid.UUID) -> Response:
        data = s.RequisitionInputSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        lines = None
        if "lines" in request.data:
            rows = s.RequisitionLineInputSerializer(data=cast(Any, request.data)["lines"], many=True)
            rows.is_valid(raise_exception=True)
            lines = _lines(rows.validated_data)
        requisitions.update(
            self._actor(), self.organization(), pk, request.headers.get("If-Match"),
            {k: values[k] for k in HEADER if k in values}, lines,
        )  # fmt: skip
        return self._respond(pk)

    @extend_schema(request=None, responses=s.RequisitionDetailSerializer)
    @idempotent
    def submit(self, request: Request, pk: uuid.UUID) -> Response:
        requisitions.submit(self._actor(), self.organization(), pk, request.headers.get("If-Match"))
        return self._respond(pk)

    @extend_schema(request=None, responses=s.RequisitionDetailSerializer)
    @idempotent
    def cancel(self, request: Request, pk: uuid.UUID) -> Response:
        requisitions.cancel(self._actor(), self.organization(), pk, request.headers.get("If-Match"))
        return self._respond(pk)


class EntitlementViewSet(OrgScopedViewSet):
    serializer_class = s.EntitlementSerializer
    queryset = EntitlementRule.objects.none()
    filter_fields = ("who_type", "mode", "is_active", "item", "category")
    search_fields = ("designation", "item__code", "item__name_en", "category__name_en")
    ordering_fields = ("who_type", "period", "qty")
    required_permission = {
        "list": entitlements.MANAGE, "retrieve": entitlements.MANAGE, "create": entitlements.MANAGE,
        "partial_update": entitlements.MANAGE, "destroy": entitlements.MANAGE, "reactivate": entitlements.MANAGE,
    }  # fmt: skip

    def _actor(self) -> User:
        return cast(User, self.request.user)

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):
            return EntitlementRule.objects.none()
        organization = self.organization()
        entitlements.ensure_may_manage(self._actor(), organization)
        return selectors.entitlement_rules(organization)

    def _respond(self, pk: uuid.UUID, code: int = status.HTTP_200_OK) -> Response:
        rule = self.get_queryset().filter(pk=pk).first()
        if rule is None:
            raise NotFoundError()
        return Response(s.EntitlementSerializer(rule).data, status=code)

    def list(self, request: Request) -> Response:
        page = self.paginate_queryset(self.filter_queryset(self.get_queryset()))
        return self.get_paginated_response(s.EntitlementSerializer(page, many=True).data)

    @extend_schema(responses=s.EntitlementSerializer)
    def retrieve(self, request: Request, pk: uuid.UUID) -> Response:
        return self._respond(pk)

    @extend_schema(request=s.EntitlementInputSerializer, responses={201: s.EntitlementSerializer})
    @idempotent
    def create(self, request: Request) -> Response:
        data = s.EntitlementInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        rule = entitlements.create_rule(self._actor(), self.organization(), data.validated_data)
        return self._respond(rule.pk, status.HTTP_201_CREATED)

    @extend_schema(request=s.EntitlementInputSerializer, responses=s.EntitlementSerializer)
    @idempotent
    def partial_update(self, request: Request, pk: uuid.UUID) -> Response:
        data = s.EntitlementInputSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        entitlements.update_rule(self._actor(), self.organization(), pk, data.validated_data)
        return self._respond(pk)

    @extend_schema(request=None, responses=s.EntitlementSerializer)
    @idempotent
    def destroy(self, request: Request, pk: uuid.UUID) -> Response:
        entitlements.set_active(self._actor(), self.organization(), pk, False)
        return self._respond(pk)

    @extend_schema(request=None, responses=s.EntitlementSerializer)
    @idempotent
    def reactivate(self, request: Request, pk: uuid.UUID) -> Response:
        entitlements.set_active(self._actor(), self.organization(), pk, True)
        return self._respond(pk)
