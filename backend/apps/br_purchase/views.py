"""br_purchase: thin DRF views (docs/API.md). Reads show only the caller's offices; another office is a 404."""

from __future__ import annotations

import uuid
from typing import Any, cast

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.br_org import selectors as org_selectors
from core.accounts.models import User
from core.common.api.pagination import PagePagination
from core.common.exceptions import NotFoundError
from core.organizations.context import current_organization
from core.rbac.api.permissions import RequiresPermission

from . import selectors, selectors_low, selectors_steps, services

RECEIVE = "br.store.receive"


def _actor(request: Request) -> User:
    return cast(User, request.user)


class _Base(APIView):
    permission_classes = [RequiresPermission]
    required_permission: dict[str, str] = {}


class PrWrite(serializers.Serializer[Any]):
    office = serializers.CharField(required=False)
    justification = serializers.CharField(max_length=500, required=False)
    lines = serializers.ListField(child=serializers.DictField(), required=False, max_length=100)


class ApproveWrite(serializers.Serializer[Any]):
    quantities = serializers.DictField(child=serializers.CharField(allow_blank=True), required=False)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class CommentWrite(serializers.Serializer[Any]):
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class ReasonWrite(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


def _one(request: Request, pk: uuid.UUID) -> Response:
    organization = current_organization(request)
    return Response(
        selectors.detail(_actor(request), organization, services.visible(_actor(request), organization, pk))
    )


class PrListView(_Base):
    required_permission = {"get": services.VIEW, "post": services.CREATE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        rows = selectors.prs(_actor(request), current_organization(request)).order_by("-created_at")
        if status := request.query_params.get("status"):
            rows = rows.filter(status=status)
        if key := request.query_params.get("office"):
            rows = rows.filter(office__key=key)
        paginator = PagePagination()
        page: list[Any] | None = paginator.paginate_queryset(rows, request)
        now = selectors_steps.waiting(current_organization(request), page or [])
        return paginator.get_paginated_response([selectors.row(x, now.get(x.pk)) for x in page or []])

    @extend_schema(request=PrWrite, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        body = PrWrite(data=request.data)
        body.is_valid(raise_exception=True)
        organization = current_organization(request)
        office = (
            org_selectors.office_qs(_actor(request), organization, services.CREATE)
            .filter(key=body.validated_data.get("office", ""))
            .first()
        )
        if office is None:
            raise NotFoundError()
        made = services.create(_actor(request), organization, office, body.validated_data)
        return Response(
            selectors.detail(_actor(request), organization, services.visible(_actor(request), organization, made.pk)),
            status=201,
        )


class LowItemsView(_Base):
    """What a store should ask for: its items below the reorder level, with a suggested quantity."""

    required_permission = {"get": services.CREATE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        office = (
            org_selectors.office_qs(_actor(request), organization, services.CREATE)
            .filter(key=request.query_params.get("office", ""), warehouse__isnull=False)
            .first()
        )
        if office is None:
            raise NotFoundError()
        return Response({"results": selectors_low.low_items(organization, office)})


class PrDetailView(_Base):
    required_permission = {"get": services.VIEW, "patch": services.CREATE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return _one(request, pk)

    @extend_schema(request=PrWrite, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request: Request, pk: uuid.UUID) -> Response:
        body = PrWrite(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        services.update(_actor(request), current_organization(request), pk, body.validated_data)
        return _one(request, pk)


class _Step(_Base):
    body: Any = None

    def run(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        raise NotImplementedError

    def __init_subclass__(cls, **kwargs: Any) -> None:
        # each step shows its own body in the API schema (the shared `post` cannot know it)
        super().__init_subclass__(**kwargs)
        plain = _Step.__dict__["post"]
        cls.post = extend_schema(request=cls.body, responses={200: OpenApiTypes.OBJECT})(  # type: ignore[method-assign]
            lambda self, request, pk: plain(self, request, pk)
        )

    def post(self, request: Request, pk: uuid.UUID) -> Response:
        data: dict[str, Any] = {}
        if self.body is not None:
            parsed = self.body(data=request.data)
            parsed.is_valid(raise_exception=True)
            data = dict(parsed.validated_data)
        self.run(request, current_organization(request), pk, data)
        return _one(request, pk)


class PrSubmitView(_Step):
    required_permission = {"post": services.CREATE}

    def run(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services.submit(_actor(request), organization, pk)


class PrCancelView(_Step):
    required_permission = {"post": services.CREATE}

    def run(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services.cancel_draft(_actor(request), organization, pk)


class PrApproveView(_Step):
    required_permission = {"post": services.APPROVE}
    body = ApproveWrite

    def run(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services.approve(_actor(request), organization, pk, data.get("quantities"), data.get("comment", ""))


class PrSendBackView(_Step):
    required_permission = {"post": services.APPROVE}
    body = CommentWrite

    def run(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services.answer(_actor(request), organization, pk, "RETURN", data["comment"])


class PrRejectView(_Step):
    required_permission = {"post": services.APPROVE}
    body = CommentWrite

    def run(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services.answer(_actor(request), organization, pk, "REJECT", data["comment"])


class PrCloseView(_Step):
    required_permission = {"post": services.CLOSE}
    body = ReasonWrite

    def run(self, request: Request, organization: Any, pk: uuid.UUID, data: dict[str, Any]) -> Any:
        return services.close(_actor(request), organization, pk, data["reason"])


class OpenLinesView(_Base):
    required_permission = {"get": RECEIVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        office = (
            org_selectors.office_qs(_actor(request), organization, RECEIVE)
            .filter(key=request.query_params.get("office", ""))
            .first()
        )
        if office is None:
            raise NotFoundError()
        return Response({"results": selectors.open_lines(organization, office)})
