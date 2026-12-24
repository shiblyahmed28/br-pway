# ruff: noqa: E501
"""br_store: thin DRF views of damage reports and pool moves (4.6). `br.store.damage` and `br.store.pool_move`; an
office out of the caller's reach is a 404."""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Sum
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from apps.br_org import selectors as org_selectors
from core.common.api.pagination import PagePagination
from core.common.exceptions import NotFoundError
from core.organizations.context import current_organization

from . import services_move
from .models import BrDamage, PoolTransfer
from .views import _actor, _Base

DAMAGE, MOVE = services_move.DAMAGE_PERM, services_move.MOVE_PERM


class DamageSerializer(serializers.Serializer[Any]):
    office = serializers.CharField()
    item = serializers.CharField()
    pool = serializers.CharField()
    grade = serializers.CharField()
    qty = serializers.CharField()
    reason = serializers.CharField(max_length=300)


class MoveSerializer(serializers.Serializer[Any]):
    office = serializers.CharField()
    item = serializers.CharField()
    grade = serializers.CharField()
    from_pool = serializers.CharField()
    to_grade = serializers.CharField(required=False, allow_blank=True)
    to_pool = serializers.CharField()
    qty = serializers.CharField()
    reason = serializers.CharField(max_length=300)


def _row(info: Any, kind: str) -> dict[str, Any]:
    doc = info.document
    lines = doc.lines.select_related("item", "pool", "grade")
    first = lines.order_by("line_no").first()
    total = lines.aggregate(t=Sum("qty"))["t"]
    out = {
        "id": str(doc.pk), "stage": info.stage, "office": info.office.key, "reason": info.reason_bn, "note": info.note, "created_at": info.created_at,
        "item": str(first.item_id) if first else None, "item_code": first.item.code if first else "", "item_name_bn": first.item.name_bn if first else "",
        "item_name_en": first.item.name_en if first else "", "pool": first.pool.code if first else "", "grade": first.grade.code if first else "", "qty": total,
    }  # fmt: skip
    if kind == "move":
        out.update(challan_no=info.challan_no, to_pool=first.to_pool.code if first and first.to_pool else "")
    return out


def _office(request: Request, key: str, perm: str) -> Any:
    organization = current_organization(request)
    office = org_selectors.office_qs(_actor(request), organization, perm).filter(key=key).first()
    if office is None or office.warehouse_id is None:
        raise NotFoundError()
    return organization, office


def _list(request: Request, model: Any, perm: str, kind: str) -> Response:
    organization = current_organization(request)
    offices = org_selectors.office_qs(_actor(request), organization, perm)
    rows = (
        model.objects.filter(organization=organization, office__in=offices)
        .select_related("document", "office")
        .order_by("-created_at")
    )
    if stage := request.query_params.get("stage"):
        rows = rows.filter(stage=stage)
    if key := request.query_params.get("office"):
        rows = rows.filter(office__key=key)
    paginator = PagePagination()
    page: list[Any] | None = paginator.paginate_queryset(rows, request)
    return paginator.get_paginated_response([_row(x, kind) for x in page or []])


def _one(request: Request, model: Any, perm: str, pk: uuid.UUID) -> Any:
    organization = current_organization(request)
    offices = org_selectors.office_qs(_actor(request), organization, perm)
    found = (
        model.objects.filter(organization=organization, office__in=offices, document_id=pk)
        .select_related("document", "office")
        .first()
    )
    if found is None:
        raise NotFoundError()
    return found


class DamageListView(_Base):
    required_permission = {"get": DAMAGE, "post": DAMAGE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        return _list(request, BrDamage, DAMAGE, "damage")

    @extend_schema(request=DamageSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        body = DamageSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        organization, office = _office(request, body.validated_data["office"], DAMAGE)
        made = services_move.propose_damage(_actor(request), organization, office, body.validated_data)
        return Response(_row(_one(request, BrDamage, DAMAGE, made.document_id), "damage"), status=201)


class DamageDetailView(_Base):
    required_permission = {"get": DAMAGE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return Response(_row(_one(request, BrDamage, DAMAGE, pk), "damage"))


class DamageCancelView(_Base):
    required_permission = {"post": DAMAGE}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _one(request, BrDamage, DAMAGE, pk)
        services_move.cancel_damage(_actor(request), current_organization(request), pk)
        return Response(_row(_one(request, BrDamage, DAMAGE, pk), "damage"))


class MoveListView(_Base):
    required_permission = {"get": MOVE, "post": MOVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        return _list(request, PoolTransfer, MOVE, "move")

    @extend_schema(request=MoveSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        body = MoveSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        organization, office = _office(request, body.validated_data["office"], MOVE)
        made = services_move.pool_move_stock(_actor(request), organization, office, body.validated_data)
        return Response(_row(_one(request, PoolTransfer, MOVE, made.document_id), "move"), status=201)


class MoveDetailView(_Base):
    required_permission = {"get": MOVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return Response(_row(_one(request, PoolTransfer, MOVE, pk), "move"))


class MoveCancelView(_Base):
    required_permission = {"post": MOVE}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _one(request, PoolTransfer, MOVE, pk)
        services_move.cancel_move(_actor(request), current_organization(request), pk)
        return Response(_row(_one(request, PoolTransfer, MOVE, pk), "move"))
