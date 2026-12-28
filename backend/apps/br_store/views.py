"""br_store: thin DRF views for the store settings (`br.settings.manage`). Defaults, chains and work types are
the Admin's: a right that covers only some offices is refused (docs/WORKFLOW.md, "Who changes master settings").
A change of a rule needs a reason."""

from __future__ import annotations

import uuid
from typing import Any, cast

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.br_org import selectors as org_selectors
from apps.br_org.models import Office
from apps.br_org.services_settings import ensure_admin
from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.organizations.context import current_organization
from core.organizations.models import Organization
from core.rbac.api.permissions import RequiresPermission
from core.settings_registry.services import need_reason

from . import selectors, services
from .models import IssueLimit
from .serializers import (
    ChainWriteSerializer,
    DefaultsWriteSerializer,
    LimitCopySerializer,
    LimitWriteSerializer,
    OverrideWriteSerializer,
    SubdivWriteSerializer,
    WorkTypeWriteSerializer,
)

MANAGE = "br.settings.manage"


def _actor(request: Request) -> User:
    return cast(User, request.user)


def _store(request: Request, organization: Organization, key: str) -> Office:
    ensure_admin(_actor(request), organization)
    office = org_selectors.office_qs(_actor(request), organization, MANAGE).filter(key=key).first()
    if office is None or office.warehouse_id is None:
        raise NotFoundError()
    return office


class _Base(APIView):
    permission_classes = [RequiresPermission]
    required_permission: dict[str, str] = {}


class StoreSettingsView(_Base):
    required_permission = {"get": MANAGE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        return Response(
            selectors.overview(organization, org_selectors.office_qs(_actor(request), organization, MANAGE))
        )


class DefaultsView(_Base):
    required_permission = {"put": MANAGE}

    @extend_schema(request=DefaultsWriteSerializer, responses={200: OpenApiTypes.OBJECT})
    def put(self, request: Request) -> Response:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        serializer = DefaultsWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        services.save_defaults(_actor(request), organization, data, reason=need_reason(str(data.pop("reason"))))
        return Response(selectors.defaults(organization))


class OverrideView(_Base):
    required_permission = {"put": MANAGE}

    @extend_schema(request=OverrideWriteSerializer, responses={200: OpenApiTypes.OBJECT})
    def put(self, request: Request) -> Response:
        organization = current_organization(request)
        serializer = OverrideWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        office = _store(request, organization, data["office"])
        services.save_override(
            _actor(request), organization, office, data["txn_type"],
            incharge=data["incharge_required"], inspection=data["inspection_required"],
            reason=need_reason(data["reason"]),
        )  # fmt: skip
        return Response(selectors.overrides(organization, [office]))


class LimitsView(_Base):
    required_permission = {"get": MANAGE, "post": MANAGE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        office = _store(request, organization, request.query_params.get("office", ""))
        return Response(selectors.limit_rows(organization, office))

    @extend_schema(request=LimitWriteSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        serializer = LimitWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = _limit_data(serializer.validated_data)
        office = _store(request, organization, str(data.pop("office", "")))
        row = services.save_limit(_actor(request), organization, office, data)
        return Response(next(r for r in selectors.limit_rows(organization, office) if r["id"] == row.pk), status=201)


def _limit_data(validated: Any) -> dict[str, Any]:
    data = dict(validated)
    if "tiers" in data:
        data["tiers"] = [{"over_factor": str(t["over_factor"]), "resolver": t["resolver"]} for t in data["tiers"]]
    return data


def _limit_office(request: Request, organization: Organization, limit_id: uuid.UUID) -> Office:
    limit = (
        IssueLimit.objects.filter(organization=organization, pk=limit_id, is_active=True)
        .select_related("office")
        .first()
    )
    if limit is None:
        raise NotFoundError()
    return _store(request, organization, limit.office.key)


class LimitDetailView(_Base):
    required_permission = {"patch": MANAGE, "delete": MANAGE}

    @extend_schema(request=LimitWriteSerializer, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request: Request, limit_id: uuid.UUID) -> Response:
        organization = current_organization(request)
        office = _limit_office(request, organization, limit_id)
        serializer = LimitWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = _limit_data(serializer.validated_data)
        data.pop("office", None)
        services.save_limit(_actor(request), organization, office, data, limit_id=limit_id)
        return Response(next(r for r in selectors.limit_rows(organization, office) if r["id"] == limit_id))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, limit_id: uuid.UUID) -> Response:
        organization = current_organization(request)
        office = _limit_office(request, organization, limit_id)
        services.remove_limit(_actor(request), organization, office, limit_id)
        return Response(status=204)


class LimitCopyView(_Base):
    required_permission = {"post": MANAGE}

    @extend_schema(request=LimitCopySerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        serializer = LimitCopySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        source = _store(request, organization, data["from_office"])
        targets = [_store(request, organization, key) for key in data["to_offices"]]
        return Response(services.copy_limits(_actor(request), organization, source, targets, replace=data["replace"]))


class ChainView(_Base):
    required_permission = {"put": MANAGE}

    @extend_schema(request=ChainWriteSerializer, responses={200: OpenApiTypes.OBJECT})
    def put(self, request: Request) -> Response:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        serializer = ChainWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        services.save_chain(
            _actor(request), organization, data["doc_type"], list(data["chain"]), reason=need_reason(data["reason"])
        )
        return Response(selectors.chains(organization))


class SubdivisionView(_Base):
    required_permission = {"put": MANAGE}

    @extend_schema(request=SubdivWriteSerializer, responses={200: OpenApiTypes.OBJECT})
    def put(self, request: Request) -> Response:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        serializer = SubdivWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        mode = services.save_subdivision_approver(
            _actor(request), organization, data["mode"], reason=need_reason(data["reason"])
        )
        return Response({"approver_subdiv": mode})


class WorkTypesView(_Base):
    required_permission = {"get": MANAGE, "post": MANAGE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        return Response(selectors.work_types(organization))

    @extend_schema(request=WorkTypeWriteSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        serializer = WorkTypeWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = services.save_work_type(_actor(request), organization, dict(serializer.validated_data))
        return Response(next(w for w in selectors.work_types(organization) if w["id"] == row.pk), status=201)


class WorkTypeDetailView(_Base):
    required_permission = {"patch": MANAGE}

    @extend_schema(request=WorkTypeWriteSerializer, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request: Request, work_type_id: uuid.UUID) -> Response:
        organization = current_organization(request)
        ensure_admin(_actor(request), organization)
        serializer = WorkTypeWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("code", None)
        services.save_work_type(_actor(request), organization, data, work_type_id=work_type_id)
        return Response(next(w for w in selectors.work_types(organization) if w["id"] == work_type_id))
