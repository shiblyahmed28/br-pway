"""br_reports: thin views of the monthly return workflow (6.3)."""

from __future__ import annotations

import uuid
from typing import Any

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.common.api.pagination import PagePagination
from core.common.exceptions import ValidationFailed
from core.organizations.context import current_organization
from core.rbac.api.permissions import RequiresPermission

from . import selectors, services, services_versions

VIEW, CHECK, SUBMIT = services.VIEW, services.CHECK, services.SUBMIT
STATUSES = ("DRAFT", "CHECKED", "SUBMITTED", "LOCKED", "NOT_SUBMITTED", "REOPEN_REQUESTED", "REOPENED")


class ReturnListView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        rows = selectors.returns(request.user, organization, VIEW)  # type: ignore[arg-type]
        status = request.query_params.get("status", "")
        if status in STATUSES:
            rows = rows.filter(status=status)
        if office := request.query_params.get("office"):
            rows = rows.filter(office__key=office)
        if month := request.query_params.get("month"):
            try:
                year, number = (int(x) for x in month.split("-"))
                rows = rows.filter(year=year, month=number)
            except ValueError:
                raise ValidationFailed("`month` must be YYYY-MM.", message_bn="`month` হবে YYYY-MM।") from None
        paginator = PagePagination()
        page = paginator.paginate_queryset(rows.order_by("-year", "-month", "office__key"), request)
        return paginator.get_paginated_response(selectors.rows(page or []))


class ReturnDetailView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        ret = selectors.one(request.user, current_organization(request), VIEW, pk)  # type: ignore[arg-type]
        return Response(selectors.detail(ret, request.user))  # type: ignore[arg-type]


class ReturnFileView(APIView):
    """The return's paper: `?fmt=pdf|xlsx`, `?pool=<code>` for the PDF of one category, `?version=<n>` for the files of
    an earlier submit. A submitted return gives the files as they were sent."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}

    @extend_schema(responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    def get(self, request: Request, pk: uuid.UUID) -> HttpResponse:
        ret = selectors.one(request.user, current_organization(request), VIEW, pk)  # type: ignore[arg-type]
        fmt = "xlsx" if request.query_params.get("fmt") == "xlsx" else "pdf"
        version = request.query_params.get("version", "")
        if version and not version.isdecimal():
            raise ValidationFailed("`version` must be a number.", message_bn="`version` একটি সংখ্যা হবে।")
        name, body = services_versions.paper(
            ret, fmt, pool=request.query_params.get("pool", ""), number=int(version) if version else None
        )
        response = HttpResponse(body, content_type=services_versions.KINDS[fmt])
        response["Content-Disposition"] = f'{"inline" if fmt == "pdf" else "attachment"}; filename="{name}"'
        return response


class _Step(APIView):
    permission_classes = [RequiresPermission]
    action = ""

    def run(self, request: Request, pk: uuid.UUID) -> Any:
        raise NotImplementedError

    @extend_schema(request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        ret = self.run(request, pk)
        ret = selectors.one(request.user, current_organization(request), VIEW, ret.pk)  # type: ignore[arg-type]
        return Response(selectors.detail(ret, request.user))  # type: ignore[arg-type]


class ReturnCheckView(_Step):
    required_permission = {"post": CHECK}

    def run(self, request: Request, pk: uuid.UUID) -> Any:
        return services.check(request.user, current_organization(request), pk)  # type: ignore[arg-type]


class ReturnSubmitView(_Step):
    required_permission = {"post": SUBMIT}

    def run(self, request: Request, pk: uuid.UUID) -> Any:
        return services.submit(request.user, current_organization(request), pk)  # type: ignore[arg-type]


class ReturnRemindView(_Step):
    required_permission = {"post": VIEW}

    def run(self, request: Request, pk: uuid.UUID) -> Any:
        return services.remind(request.user, current_organization(request), pk)  # type: ignore[arg-type]


class ReturnReopenView(_Step):
    required_permission = {"post": SUBMIT}

    def run(self, request: Request, pk: uuid.UUID) -> Any:
        data: Any = request.data
        reason = str(data.get("reason", ""))
        return services.request_reopen(request.user, current_organization(request), pk, reason)  # type: ignore[arg-type]


class ReturnAnswerView(_Step):
    """The approver's APPROVE or REJECT of a re-open request, from the monthly return page (the engine checks that the
    caller is one of the approvers, so the permission is only the door)."""

    required_permission = {"post": "br.return.reopen_approve"}

    def run(self, request: Request, pk: uuid.UUID) -> Any:
        data: Any = request.data
        action = str(data.get("action", "")).upper()
        if action not in ("APPROVE", "REJECT"):
            raise ValidationFailed("`action` must be APPROVE or REJECT.", message_bn="`action` হবে APPROVE বা REJECT।")
        return services.answer(request.user, current_organization(request), pk, action, str(data.get("comment", "")))  # type: ignore[arg-type]
