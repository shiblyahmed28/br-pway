"""br_store: thin DRF views of requisitions and returns (4.5). Core's requisition permissions apply (create, approve,
issue); who sees what is core's requisition scope. Returns need `br.store.receive`."""

from __future__ import annotations

import uuid
from typing import Any

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from apps.br_org import selectors as org_selectors
from core.common.api.pagination import PagePagination
from core.common.exceptions import NotFoundError
from core.organizations.context import current_organization

from . import selectors_req, services_req
from .views import _actor, _Base

CREATE, APPROVE, ISSUE = "workflow.requisition.create", services_req.APPROVE, services_req.ISSUE


class ReqWriteSerializer(serializers.Serializer[Any]):
    office = serializers.CharField(required=False)
    via = serializers.CharField(required=False)
    requester = serializers.CharField(required=False, allow_blank=True)
    collector = serializers.CharField(required=False, allow_blank=True)
    gang = serializers.CharField(required=False, allow_blank=True)
    purpose = serializers.CharField(required=False, allow_blank=True, max_length=500)
    required_by = serializers.DateField(required=False, allow_null=True)
    work = serializers.DictField(required=False)
    lines = serializers.ListField(child=serializers.DictField(), required=False)


class ActSerializer(serializers.Serializer[Any]):
    quantities = serializers.DictField(required=False)
    comment = serializers.CharField(required=False, allow_blank=True, max_length=500)
    to = serializers.UUIDField(required=False, allow_null=True)
    issue = serializers.CharField(required=False, allow_blank=True)
    code = serializers.CharField(required=False, allow_blank=True)
    challenge_id = serializers.CharField(required=False, allow_blank=True)
    idempotency_key = serializers.CharField(required=False, allow_blank=True, max_length=40)


class ReturnSerializer(serializers.Serializer[Any]):
    line_no = serializers.IntegerField(min_value=1)
    qty = serializers.CharField()
    grade = serializers.CharField()
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)


def _answer(request: Request, pk: uuid.UUID, status: int = 200) -> Response:
    organization = current_organization(request)
    info = services_req.visible(_actor(request), organization, pk)
    return Response(selectors_req.detail(_actor(request), organization, info), status=status)


class ReqListView(_Base):
    required_permission = {"get": CREATE, "post": CREATE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        mine = request.query_params.get("mine") == "1"  # the phone app lists the person's own ones only
        rows = (selectors_req.own if mine else selectors_req.requisitions)(_actor(request), organization)
        if key := request.query_params.get("office"):
            rows = rows.filter(office__key=key)
        tab = request.query_params.get("tab")
        counts = selectors_req.counts(rows)
        if tab in selectors_req.TABS:
            rows = rows.filter(selectors_req.TABS[tab])
        paginator = PagePagination()
        page = paginator.paginate_queryset(rows.order_by("-requisition__created_at"), request)
        response = paginator.get_paginated_response(selectors_req.rows(list(page or [])))
        response.data["counts"] = counts
        return response

    @extend_schema(request=ReqWriteSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        body = ReqWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        organization = current_organization(request)
        office = (
            org_selectors.office_qs(_actor(request), organization, CREATE)
            .filter(key=body.validated_data.get("office", ""))
            .first()
        )
        if office is None or office.warehouse_id is None:
            raise NotFoundError()
        made = services_req.create_requisition(_actor(request), organization, office, body.validated_data)
        return _answer(request, made.pk, 201)


class ReqDetailView(_Base):
    required_permission = {"get": CREATE, "patch": CREATE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return _answer(request, pk)

    @extend_schema(request=ReqWriteSerializer, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request: Request, pk: uuid.UUID) -> Response:
        services_req.visible(_actor(request), current_organization(request), pk)
        body = ReqWriteSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        services_req.update_requisition(_actor(request), current_organization(request), pk, body.validated_data)
        return _answer(request, pk)


class _Step(_Base):
    """POST /br/requisitions/{id}/<step>/ : one answer or one move; the detail comes back."""

    def run(self, actor: Any, organization: Any, pk: uuid.UUID, body: dict[str, Any]) -> Any:
        raise NotImplementedError

    @extend_schema(request=ActSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        body = ActSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        organization = current_organization(request)
        services_req.visible(_actor(request), organization, pk)
        extra = self.run(_actor(request), organization, pk, body.validated_data)
        try:
            response = _answer(request, pk)
        except NotFoundError:  # sent back: a draft is the requester's again and the approver no longer sees it
            response = Response({"id": str(pk), "state": "DRAFT"})
        if isinstance(extra, dict):
            response.data = {**response.data, **extra}
        return response


class ReqSubmitView(_Step):
    required_permission = {"post": CREATE}

    def run(self, actor: Any, organization: Any, pk: uuid.UUID, body: dict[str, Any]) -> None:
        services_req.submit(actor, organization, pk)


class ReqCancelView(_Step):
    required_permission = {"post": CREATE}

    def run(self, actor: Any, organization: Any, pk: uuid.UUID, body: dict[str, Any]) -> None:
        services_req.cancel(actor, organization, pk)


class ReqApproveView(_Step):
    required_permission = {"post": APPROVE}

    def run(self, actor: Any, organization: Any, pk: uuid.UUID, body: dict[str, Any]) -> None:
        services_req.approve(actor, organization, pk, body.get("quantities"), body.get("comment", ""))


class ReqSendBackView(_Step):
    required_permission = {"post": APPROVE}

    def run(self, actor: Any, organization: Any, pk: uuid.UUID, body: dict[str, Any]) -> None:
        services_req.send_back(actor, organization, pk, body.get("comment", ""))


class ReqRejectView(_Step):
    required_permission = {"post": APPROVE}

    def run(self, actor: Any, organization: Any, pk: uuid.UUID, body: dict[str, Any]) -> None:
        services_req.reject(actor, organization, pk, body.get("comment", ""))


class ReqForwardView(_Step):
    required_permission = {"post": APPROVE}

    def run(self, actor: Any, organization: Any, pk: uuid.UUID, body: dict[str, Any]) -> None:
        services_req.forward(actor, organization, pk, body.get("to"), body.get("comment", ""))


class ReqForwardTargetsView(_Base):
    required_permission = {"get": APPROVE}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        users = services_req.forward_targets(_actor(request), current_organization(request), pk)
        return Response([{"id": str(u.pk), "name": u.display_name} for u in users])


class ReqIssueView(_Step):
    required_permission = {"post": ISSUE}

    def run(self, actor: Any, organization: Any, pk: uuid.UUID, body: dict[str, Any]) -> None:
        services_req.issue(actor, organization, pk, body.get("quantities"), body.get("idempotency_key") or None)


class ReqReadyView(_Step):
    required_permission = {"post": ISSUE}

    def run(self, actor: Any, organization: Any, pk: uuid.UUID, body: dict[str, Any]) -> None:
        services_req.mark_ready(actor, organization, pk, body.get("issue"))


class ReqCollectCodeView(_Step):
    required_permission = {"post": ISSUE}

    def run(self, actor: Any, organization: Any, pk: uuid.UUID, body: dict[str, Any]) -> dict[str, Any]:
        return {"collect": services_req.request_collect_code(actor, organization, pk, body.get("issue"))}


class ReqCollectView(_Step):
    required_permission = {"post": ISSUE}

    def run(self, actor: Any, organization: Any, pk: uuid.UUID, body: dict[str, Any]) -> None:
        services_req.collect(
            actor, organization, pk, body.get("issue"), body.get("code", ""), body.get("challenge_id", "")
        )


class ReqReturnView(_Base):
    required_permission = {"post": services_req.RECEIVE}

    @extend_schema(request=ReturnSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        body = ReturnSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        v = body.validated_data
        services_req.create_return(
            _actor(request), current_organization(request), pk, v["line_no"], v["qty"], v["grade"], v.get("reason", "")
        )
        return _answer(request, pk, 201)
