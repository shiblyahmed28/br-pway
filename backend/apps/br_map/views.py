"""br_map: thin DRF views. Everything needs `br.map.view` (the role's map flag)."""

from __future__ import annotations

import uuid
from typing import Any

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.organizations.context import current_organization
from core.rbac.api.permissions import RequiresPermission

from . import selectors

VIEW = "br.map.view"


class _Base(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}


class LayerView(_Base):
    """`GET /br/map/layers/{lines|segments|stations|offices|places}.geojson`: a GeoJSON FeatureCollection."""

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, kind: str) -> Response:
        data = selectors.layer(request.user, current_organization(request), kind)  # type: ignore[arg-type]
        if data is None:
            raise NotFound()
        return Response(data, content_type="application/geo+json")


class DetailView(_Base):
    """`GET /br/map/{stations|segments|lines|places}/{id}/`: what the popup shows."""

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, kind: str, ident: str) -> Response:
        org = current_organization(request)
        found: dict[str, Any] | None
        if kind == "stations":
            found = selectors.station_detail(org, ident)
        elif kind == "lines":
            found = selectors.line_detail(org, ident)
        elif kind in ("segments", "places"):
            try:
                pk = uuid.UUID(ident)
            except ValueError:
                raise NotFound() from None
            found = selectors.segment_detail(org, pk) if kind == "segments" else selectors.place_detail(org, pk)
        else:
            found = None
        if found is None:
            raise NotFound()
        return Response(found)
