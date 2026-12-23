"""br_dash: thin DRF views."""

from __future__ import annotations

from typing import Any

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.organizations.context import current_organization
from core.rbac.api.permissions import ANY_MEMBER, RequiresPermission

from . import selectors


class DashboardView(APIView):
    """`GET /br/dashboard/{type}/?offices=A,B`: the widgets of one dashboard. The type must be one of the caller's
    own (their roles' dashboards, Admin for office managers): any other is 404. `offices` only narrows the scope."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER}

    @extend_schema(
        parameters=[
            OpenApiParameter("offices", str, description="Store keys, comma separated; intersected with scope")
        ],
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request: Request, kind: str) -> Response:
        organization = current_organization(request)
        kind = kind.upper()
        if kind not in selectors.allowed_types(request.user, organization):  # type: ignore[arg-type]
            raise NotFound()
        raw = (request.query_params.get("offices") or "").replace("\x00", "")
        wanted = [k.strip()[:60] for k in raw.split(",") if k.strip()][:60]  # no NUL bytes, bounded length and count
        data: dict[str, Any] = selectors.dashboard(request.user, organization, kind, wanted)  # type: ignore[arg-type]
        return Response(data)
