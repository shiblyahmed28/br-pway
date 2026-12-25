"""br_reports: thin views of the scheduled reports (6.6). Each person sees and changes only their own."""

from __future__ import annotations

import uuid
from typing import Any

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.organizations.context import current_organization
from core.rbac.api.permissions import RequiresPermission

from . import selectors
from . import services_schedule as services
from .models import ReportSchedule

PERM = services.SCHEDULE


def _row(x: ReportSchedule) -> dict[str, Any]:
    from .catalogue import get

    report = get(x.report_code)
    return {
        "id": str(x.pk), "report_code": x.report_code, "report_bn": report.name_bn if report else x.report_code,
        "report_en": report.name_en if report else x.report_code, "fmt": x.fmt, "frequency": x.frequency,
        "weekday": x.weekday, "day_of_month": x.day_of_month, "params": x.params, "active": x.active,
        "last_sent_on": x.last_sent_on.isoformat() if x.last_sent_on else None, "last_status": x.last_status,
        "owner": str(x.owner_id), "owner_name": x.owner.display_name or x.owner.username,
    }  # fmt: skip


class ScheduleListView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": PERM, "post": PERM}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        rows = services.mine(request.user, current_organization(request)).select_related("owner")  # type: ignore[arg-type]
        return Response({"results": [_row(x) for x in rows]})

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        data: Any = request.data
        row = services.create(request.user, current_organization(request), dict(data))  # type: ignore[arg-type]
        return Response(_row(row), status=status.HTTP_201_CREATED)


class SchedulePeopleView(APIView):
    """The picker "for someone else": names and posts within the caller's offices (`?q=`)."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": services.SCHEDULE_OTHERS}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        return Response(selectors.schedule_people(request.user, organization, request.query_params.get("q", "")))  # type: ignore[arg-type]


class ScheduleDetailView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": PERM, "patch": PERM, "delete": PERM}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return Response(_row(services.one(request.user, current_organization(request), pk)))  # type: ignore[arg-type]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request: Request, pk: uuid.UUID) -> Response:
        data: Any = request.data
        return Response(_row(services.update(request.user, current_organization(request), pk, dict(data))))  # type: ignore[arg-type]

    @extend_schema(responses={204: None})
    def delete(self, request: Request, pk: uuid.UUID) -> Response:
        services.remove(request.user, current_organization(request), pk)  # type: ignore[arg-type]
        return Response(status=status.HTTP_204_NO_CONTENT)


class ScheduleSendView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": PERM}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        return Response(_row(services.send_now(request.user, current_organization(request), pk)))  # type: ignore[arg-type]
