"""Notification API (docs/API.md). Thin: the rules are in `notify/services.py` and `notify/selectors.py`."""

from __future__ import annotations

import uuid
from typing import Any, cast

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.common.api.exceptions import _request_language
from core.common.api.pagination import PagePagination
from core.common.exceptions import NotFoundError, ValidationFailed
from core.organizations.context import current_organization
from core.rbac.api.permissions import ANY_MEMBER, RequiresPermission

from . import selectors, services
from .serializers import (
    DeliverySerializer,
    InboxSerializer,
    MatrixUpdateSerializer,
    MineSerializer,
    TemplateSaveSerializer,
)

MANAGE, LOG = "br.notify.manage", "br.notify.log"


class MatrixView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": MANAGE, "put": MANAGE}

    @extend_schema(responses=dict)
    def get(self, request: Request) -> Response:
        return Response(selectors.matrix())

    @extend_schema(request=MatrixUpdateSerializer, responses=dict)
    def put(self, request: Request) -> Response:
        data = MatrixUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.set_cells(cast(Any, request.user), data.validated_data["cells"])
        return Response(selectors.matrix())


class TemplatesView(APIView):
    """GET every wording; PUT saves one (the Admin's own); DELETE `?event_code&channel&lang` resets it."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": MANAGE, "put": MANAGE, "delete": MANAGE}

    @extend_schema(responses=dict)
    def get(self, request: Request) -> Response:
        return Response({"results": selectors.templates()})

    @extend_schema(request=TemplateSaveSerializer, responses=dict)
    def put(self, request: Request) -> Response:
        data = TemplateSaveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        row = services.save_template(cast(Any, request.user), data.validated_data)
        return Response(
            {"event_code": row.event_code, "channel": row.channel, "lang": row.lang, "version": row.version}
        )

    @extend_schema(responses=None)
    def delete(self, request: Request) -> Response:
        params = request.query_params
        if not all(params.get(k) for k in ("event_code", "channel", "lang")):
            raise ValidationFailed(
                "event_code, channel and lang are required.", message_bn="event_code, channel ও lang দিন।"
            )
        services.reset_template(cast(Any, request.user), params["event_code"], params["channel"], params["lang"])
        return Response(status=204)


class TemplatePreviewView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": MANAGE}

    @extend_schema(request=dict, responses=dict)
    def post(self, request: Request) -> Response:
        data = request.data if isinstance(request.data, dict) else {}
        return Response(services.preview(data))


class DeliveriesView(APIView):
    """The delivery log, newest first. Filters: event, channel, status, office (key), from, to (dates), q."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": LOG}

    @extend_schema(responses=DeliverySerializer(many=True))
    def get(self, request: Request) -> Response:
        user = cast(Any, request.user)
        queryset = selectors.visible_deliveries(user, current_organization(request), LOG)
        try:
            queryset = selectors.filter_deliveries(queryset, request.query_params)
        except ValueError:
            raise ValidationFailed("Dates are written YYYY-MM-DD.", message_bn="তারিখ YYYY-MM-DD লিখুন।") from None
        paginator = PagePagination()
        rows = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(DeliverySerializer(rows, many=True).data)


class DeliveryResendView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": MANAGE}

    @extend_schema(request=None, responses=DeliverySerializer)
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        user = cast(Any, request.user)
        row = selectors.visible_deliveries(user, current_organization(request), MANAGE).filter(pk=pk).first()
        if row is None:
            raise NotFoundError()
        return Response(DeliverySerializer(services.resend(row)).data)


class InboxView(APIView):
    """The signed-in person's in-app messages, newest first (`?unread=1` for the unread ones)."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER}

    @extend_schema(responses=InboxSerializer(many=True))
    def get(self, request: Request) -> Response:
        queryset = selectors.inbox(cast(Any, request.user))
        if request.query_params.get("unread") in ("1", "true"):
            queryset = queryset.filter(read_at__isnull=True)
        paginator = PagePagination()
        rows = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(
            InboxSerializer(rows, many=True, context={"lang": _request_language(request)}).data
        )


class MineView(APIView):
    """Everything sent to the signed-in person on every channel, with its status (D-BR-061)."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER}

    @extend_schema(responses=MineSerializer(many=True))
    def get(self, request: Request) -> Response:
        paginator = PagePagination()
        rows = paginator.paginate_queryset(selectors.mine(cast(Any, request.user)), request)
        return paginator.get_paginated_response(MineSerializer(rows, many=True).data)


class PostsView(APIView):
    """The posts a matrix row may be added for (from the role templates) (D-BR-062)."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": MANAGE}

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        from apps.br_org import selectors as org_selectors

        return Response(org_selectors.template_posts())


class InboxCountView(APIView):
    """The number on the bell."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER}

    @extend_schema(responses=dict)
    def get(self, request: Request) -> Response:
        return Response({"unread": selectors.unread_count(cast(Any, request.user))})


class InboxReadView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": ANY_MEMBER}

    @extend_schema(request=None, responses=InboxSerializer)
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        row = selectors.inbox(cast(Any, request.user)).filter(pk=pk).first()
        if row is None:
            raise NotFoundError()
        return Response(InboxSerializer(services.mark_read(row), context={"lang": _request_language(request)}).data)


class InboxReadAllView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": ANY_MEMBER}

    @extend_schema(request=None, responses=dict)
    def post(self, request: Request) -> Response:
        return Response({"marked": services.mark_all_read(cast(Any, request.user))})
