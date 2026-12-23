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
from core.rbac.selectors import has_permission

from . import selectors, serializers, services_edit
from .models import Place, RailLine, Station, TrackSegment

VIEW = "br.map.view"
EDIT = "br.map.edit"


class _Base(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}


def _data(serializer_class: type[Any], request: Request) -> dict[str, Any]:
    serializer = serializer_class(data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    return dict(serializer.validated_data)


class LayerView(_Base):
    """`GET /br/map/layers/{lines|segments|stations|offices|places}.geojson`: a GeoJSON FeatureCollection."""

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, kind: str) -> Response:
        org = current_organization(request)
        hidden = request.query_params.get("hidden") == "1" and has_permission(request.user, org, "br.map.edit")  # type: ignore[arg-type]
        data = selectors.layer(request.user, org, kind, hidden)  # type: ignore[arg-type]
        if data is None:
            raise NotFound()
        return Response(data, content_type="application/geo+json")


class ConfigView(_Base):
    """`GET /br/map/config/`: the label zoom levels and default view from the settings registry."""

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        return Response(selectors.config(current_organization(request)))


class DetailView(_Base):
    required_permission = {"get": VIEW, "patch": EDIT}

    """`GET /br/map/{stations|segments|lines|places|offices}/{id}/`: what the popup shows."""

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, kind: str, ident: str) -> Response:
        org = current_organization(request)
        found: dict[str, Any] | None
        ids = has_permission(request.user, org, "br.hrm.manage")  # type: ignore[arg-type]
        if kind == "stations":
            found = selectors.station_detail(org, ident, ids)
        elif kind == "lines":
            found = selectors.line_detail(org, ident)
        elif kind == "offices":
            try:
                found = selectors.office_detail(request.user, org, uuid.UUID(ident))  # type: ignore[arg-type]
            except ValueError:
                raise NotFound() from None
        elif kind in ("segments", "places"):
            try:
                pk = uuid.UUID(ident)
            except ValueError:
                raise NotFound() from None
            found = selectors.segment_detail(org, pk, ids) if kind == "segments" else selectors.place_detail(org, pk)
        else:
            found = None
        if found is None:
            raise NotFound()
        return Response(found)

    @extend_schema(request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request: Request, kind: str, ident: str) -> Response:
        """Edit details (`br.map.edit`): a station or line by code, a segment or place by id. Geometry never changes."""
        org = current_organization(request)
        actor = request.user
        if kind == "stations":
            obj = Station.objects.filter(organization=org, code=ident).first()
            if obj is None:
                raise NotFound()
            services_edit.update_station(actor, obj, **_data(serializers.StationUpdateSerializer, request))  # type: ignore[arg-type]
            return Response(selectors.station_detail(org, obj.code, has_permission(actor, org, "br.hrm.manage")))
        if kind == "lines":
            line = RailLine.objects.filter(organization=org, code=ident).first()
            if line is None:
                raise NotFound()
            services_edit.update_line(actor, line, **_data(serializers.LineUpdateSerializer, request))  # type: ignore[arg-type]
            return Response(selectors.line_detail(org, line.code))
        try:
            pk = uuid.UUID(ident)
        except ValueError:
            raise NotFound() from None
        if kind == "segments":
            seg = TrackSegment.objects.filter(organization=org, pk=pk).select_related("line").first()
            if seg is None:
                raise NotFound()
            services_edit.update_segment(actor, seg, **_data(serializers.SegmentUpdateSerializer, request))  # type: ignore[arg-type]
            return Response(selectors.segment_detail(org, pk, has_permission(actor, org, "br.hrm.manage")))
        if kind == "places":
            place = Place.objects.filter(organization=org, pk=pk).first()
            if place is None:
                raise NotFound()
            services_edit.update_place(actor, place, **_data(serializers.PlaceUpdateSerializer, request))  # type: ignore[arg-type]
            return Response(selectors.place_detail(org, pk))
        raise NotFound()


class PlaceCreateView(APIView):
    """`POST /br/map/places/`: a point place put on the map."""

    permission_classes = [RequiresPermission]
    required_permission = {"post": EDIT}

    @extend_schema(request=serializers.PlaceCreateSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        org = current_organization(request)
        serializer = serializers.PlaceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        place = services_edit.create_place(request.user, org, **serializer.validated_data)  # type: ignore[arg-type]
        return Response(selectors.place_detail(org, place.pk), status=201)


class JurisdictionView(APIView):
    """`PUT /br/map/lines/{code}/jurisdiction/`: replace the km ranges of a line (no overlaps)."""

    permission_classes = [RequiresPermission]
    required_permission = {"put": EDIT}

    @extend_schema(request=serializers.JurisdictionSerializer, responses={200: OpenApiTypes.OBJECT})
    def put(self, request: Request, code: str) -> Response:
        org = current_organization(request)
        line = RailLine.objects.filter(organization=org, code=code).first()
        if line is None:
            raise NotFound()
        serializer = serializers.JurisdictionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services_edit.set_jurisdiction(request.user, line, serializer.validated_data["ranges"])  # type: ignore[arg-type]
        return Response(selectors.line_detail(org, code))
