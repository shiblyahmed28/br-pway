"""br_store: thin DRF views of the limits per post and person (13.2). Changing them is the Admin's (`_store`,
`ensure_admin`); `LimitCheckView` tells everybody who writes a stock out or a requisition where they stand."""

from __future__ import annotations

import uuid
from typing import Any

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from apps.br_org.api_permissions import RequiresAnyPermission
from apps.br_org.models import Office
from apps.br_org.services_settings import ensure_admin
from core.common.exceptions import NotFoundError, ValidationFailed
from core.organizations.context import current_organization
from core.organizations.models import Organization

from . import selectors_limits, services_limits, services_limits_excel
from .models import PostLimit
from .serializers import LimitCheckSerializer, LimitCopySerializer, LimitWriteSerializer
from .services_limits import CREATE, ISSUE, OUT
from .views import MANAGE, _actor, _Base, _store

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _place(request: Request, organization: Organization, key: str) -> Office | None:
    """The store named, or None for "every store". The Admin's only."""
    ensure_admin(_actor(request), organization)
    return _store(request, organization, key) if key else None


class LimitsView(_Base):
    """The limits of one store (`?office=`); with no store named, those that hold for every store."""

    required_permission = {"get": MANAGE, "post": MANAGE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        office = _place(request, organization, request.query_params.get("office", ""))
        return Response([selectors_limits.limit_row(x) for x in selectors_limits.limits(organization, office)])

    @extend_schema(request=LimitWriteSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        body = LimitWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = dict(body.validated_data)
        office = _place(request, organization, str(data.pop("office", "")))
        row = services_limits.save_limit(_actor(request), organization, office, data)
        return Response(selectors_limits.limit_row(row), status=201)


class LimitDetailView(_Base):
    required_permission = {"patch": MANAGE, "delete": MANAGE}

    def _row(self, request: Request, limit_id: uuid.UUID) -> PostLimit:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        row = selectors_limits.limits(organization, every=True).filter(pk=limit_id).first()
        if row is None:
            raise NotFoundError()
        _place(request, organization, row.office.key if row.office else "")
        return row

    @extend_schema(request=LimitWriteSerializer, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request: Request, limit_id: uuid.UUID) -> Response:
        """The two numbers; for another post, person or item make another limit."""
        row = self._row(request, limit_id)
        body = LimitWriteSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        numbers = {k: v for k, v in body.validated_data.items() if k in ("per_issue", "per_month")}
        saved = services_limits.save_limit(_actor(request), row.organization, row.office, numbers, limit_id=row.pk)
        return Response(selectors_limits.limit_row(saved))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, limit_id: uuid.UUID) -> Response:
        row = self._row(request, limit_id)
        services_limits.remove_limit(_actor(request), row.organization, row.pk)
        return Response(status=204)


class LimitCopyView(_Base):
    required_permission = {"post": MANAGE}

    @extend_schema(request=LimitCopySerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        body = LimitCopySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        source = _place(request, organization, data["from_office"])
        targets = [_store(request, organization, key) for key in data["to_offices"]]
        return Response(
            services_limits.copy_limits(_actor(request), organization, source, targets, replace=data["replace"])
        )


class LimitExcelView(_Base):
    """The limits as one Excel file. `POST ?check=1` only says what the file would change."""

    required_permission = {"get": MANAGE, "post": MANAGE}
    parser_classes = [MultiPartParser]

    @extend_schema(responses={(200, XLSX): bytes})
    def get(self, request: Request) -> HttpResponse:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        response = HttpResponse(services_limits_excel.export_xlsx(organization), content_type=XLSX)
        response["Content-Disposition"] = 'attachment; filename="limits.xlsx"'
        return response

    @extend_schema(request={"multipart/form-data": OpenApiTypes.OBJECT}, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        upload: Any = request.FILES.get("file")
        if upload is None:
            raise ValidationFailed("A file is required.", message_bn="ফাইল আবশ্যক।")
        save = request.query_params.get("check") != "1"
        return Response(services_limits_excel.import_xlsx(_actor(request), organization, upload.read(), save=save))


class LimitCheckView(_Base):
    """Where a person stands before a paper is sent: per line the limit, what was drawn this month and what is left."""

    permission_classes = [RequiresAnyPermission]
    required_permission = {"post": (CREATE, ISSUE, OUT)}  # type: ignore[dict-item]

    @extend_schema(request=LimitCheckSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        body = LimitCheckSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        checks = services_limits.check_for(_actor(request), current_organization(request), body.validated_data)
        return Response([c.shown() for c in checks])
