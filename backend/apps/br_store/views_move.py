# ruff: noqa: E501
"""br_store: thin DRF views of damage reports and pool moves (4.6). `br.store.damage` and `br.store.pool_move`; an
office out of the caller's reach is a 404."""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Count, OuterRef, Prefetch, Subquery
from django.db.models.functions import Coalesce
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from apps.br_org import selectors as org_selectors
from apps.inventory.models import StockDocumentLine
from core.common.api.pagination import PagePagination
from core.common.exceptions import NotFoundError
from core.files.models import Attachment
from core.organizations.context import current_organization

from . import services_move
from .models import BrDamage, PoolTransfer
from .selectors_reverse import with_reversals
from .views import _actor, _Base

DAMAGE, MOVE = services_move.DAMAGE_PERM, services_move.MOVE_PERM


class DamageLineSerializer(serializers.Serializer[Any]):
    item = serializers.CharField()
    pool = serializers.CharField()
    grade = serializers.CharField()
    qty = serializers.CharField(max_length=30)


class DamageSerializer(serializers.Serializer[Any]):
    office = serializers.CharField()
    lines = DamageLineSerializer(many=True, allow_empty=False)
    reason = serializers.CharField(max_length=300)


class MoveLineSerializer(serializers.Serializer[Any]):
    item = serializers.CharField()
    grade = serializers.CharField()
    from_pool = serializers.CharField()
    to_grade = serializers.CharField(required=False, allow_blank=True)
    to_pool = serializers.CharField()
    qty = serializers.CharField(max_length=30)


class MoveSerializer(serializers.Serializer[Any]):
    office = serializers.CharField()
    lines = MoveLineSerializer(many=True, allow_empty=False)
    reason = serializers.CharField(max_length=300)


def _lines(doc: Any) -> list[dict[str, Any]]:
    """As entered: what lies in several places is one line again."""
    out: dict[tuple[Any, ...], dict[str, Any]] = {}
    for x in doc.lines.all():
        to = (x.to_pool.code if x.to_pool else "", x.to_grade.code if x.to_grade else "")
        key = (x.item_id, x.pool_id, x.grade_id, *to)
        if key in out:
            out[key]["qty"] += x.qty
            continue
        out[key] = {
            "item": str(x.item_id), "item_code": x.item.code, "item_name_bn": x.item.name_bn, "item_name_en": x.item.name_en,
            "uom": x.item.base_uom.code, "pool": x.pool.code, "grade": x.grade.code, "qty": x.qty, "to_pool": to[0], "to_grade": to[1],
        }  # fmt: skip
    return list(out.values())


def _row(info: Any, kind: str, user: Any) -> dict[str, Any]:
    out = {
        "id": str(info.document_id), "stage": info.stage, "office": info.office.key, "reason": info.reason_bn, "note": info.note,
        "mine": info.created_by_id == user.pk, "created_at": info.created_at, "lines": _lines(info.document), "photos": info.photos,
    }  # fmt: skip
    if kind == "move":
        out["challan_no"] = info.challan_no
    return out


def _rows(model: Any, organization: Any) -> Any:
    lines = StockDocumentLine.objects.select_related("item__base_uom", "pool", "grade", "to_pool", "to_grade")
    photos = Attachment.objects.filter(
        owner_type=services_move.PAPER_OWNER, owner_id=OuterRef("document_id"), is_active=True
    )
    return (
        model.objects.filter(organization=organization)
        .select_related("document", "office")
        .prefetch_related(Prefetch("document__lines", queryset=lines.order_by("line_no")))
        .annotate(
            photos=Coalesce(Subquery(photos.order_by().values("owner_id").annotate(n=Count("pk")).values("n")), 0)
        )
    )


def _office(request: Request, key: str, perm: str) -> Any:
    organization = current_organization(request)
    office = org_selectors.office_qs(_actor(request), organization, perm).filter(key=key).first()
    if office is None or office.warehouse_id is None:
        raise NotFoundError()
    return organization, office


def _list(request: Request, model: Any, perm: str, kind: str) -> Response:
    organization, user = current_organization(request), _actor(request)
    offices = org_selectors.office_qs(_actor(request), organization, perm)
    rows = _rows(model, organization).filter(office__in=offices).order_by("-created_at")
    if stage := request.query_params.get("stage"):
        rows = rows.filter(stage=stage)
    if key := request.query_params.get("office"):
        rows = rows.filter(office__key=key)
    paginator = PagePagination()
    page: list[Any] | None = paginator.paginate_queryset(rows, request)
    paper = "damage" if kind == "damage" else "category_move"
    return paginator.get_paginated_response(
        with_reversals(organization, paper, [_row(x, kind, user) for x in page or []])
    )


def _one(request: Request, model: Any, perm: str, pk: uuid.UUID) -> Any:
    organization = current_organization(request)
    offices = org_selectors.office_qs(_actor(request), organization, perm)
    found = _rows(model, organization).filter(office__in=offices, document_id=pk).first()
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
        return Response(_row(_one(request, BrDamage, DAMAGE, made.document_id), "damage", _actor(request)), status=201)


class DamageDetailView(_Base):
    required_permission = {"get": DAMAGE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return Response(_row(_one(request, BrDamage, DAMAGE, pk), "damage", _actor(request)))


class DamageSubmitView(_Base):
    """Correct a report that was sent back and send it again. The answer carries the new id."""

    required_permission = {"post": DAMAGE}

    @extend_schema(request=DamageSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        info = _one(request, BrDamage, DAMAGE, pk)
        body = DamageSerializer(data={**dict(request.data), "office": info.office.key})
        body.is_valid(raise_exception=True)
        made = services_move.correct_damage(_actor(request), current_organization(request), pk, body.validated_data)
        return Response(_row(_one(request, BrDamage, DAMAGE, made.document_id), "damage", _actor(request)))


class DamageCancelView(_Base):
    required_permission = {"post": DAMAGE}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _one(request, BrDamage, DAMAGE, pk)
        services_move.cancel_damage(_actor(request), current_organization(request), pk)
        return Response(_row(_one(request, BrDamage, DAMAGE, pk), "damage", _actor(request)))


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
        return Response(_row(_one(request, PoolTransfer, MOVE, made.document_id), "move", _actor(request)), status=201)


class MoveDetailView(_Base):
    required_permission = {"get": MOVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return Response(_row(_one(request, PoolTransfer, MOVE, pk), "move", _actor(request)))


class MoveSubmitView(_Base):
    """Correct a move that was sent back and send it again."""

    required_permission = {"post": MOVE}

    @extend_schema(request=MoveSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        info = _one(request, PoolTransfer, MOVE, pk)
        body = MoveSerializer(data={**dict(request.data), "office": info.office.key})
        body.is_valid(raise_exception=True)
        services_move.correct_move(_actor(request), current_organization(request), pk, body.validated_data)
        return Response(_row(_one(request, PoolTransfer, MOVE, pk), "move", _actor(request)))


class MoveCancelView(_Base):
    required_permission = {"post": MOVE}

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        _one(request, PoolTransfer, MOVE, pk)
        services_move.cancel_move(_actor(request), current_organization(request), pk)
        return Response(_row(_one(request, PoolTransfer, MOVE, pk), "move", _actor(request)))
