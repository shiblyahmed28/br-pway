"""br_org: acting persons, and a store going live (thin; the rules are in `services_acting` and `golive`)."""

from __future__ import annotations

import uuid

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.accounts.models import User
from core.common.exceptions import ValidationFailed
from core.organizations.context import current_organization
from core.rbac.api.permissions import RequiresPermission

from . import golive, selectors, services_acting
from .serializers_acting import ActingSerializer, ActingWriteSerializer, ReadinessSerializer, acting_data
from .views import MANAGE, VIEW, _actor, _data

ACTING = "br.acting.manage"


class ActingListView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW, "post": ACTING}

    @extend_schema(responses=ActingSerializer(many=True))
    def get(self, request: Request) -> Response:
        actor = _actor(request)
        return Response(acting_data(services_acting.acting_of(actor, current_organization(request)), actor))

    @extend_schema(request=ActingWriteSerializer, responses=ActingSerializer)
    def post(self, request: Request) -> Response:
        organization, actor = current_organization(request), _actor(request)
        data = _data(ActingWriteSerializer, request)
        office = selectors.visible_office_or_404(actor, organization, data["office"], ACTING)
        allowed = {e.user_id for e in services_acting.candidates(actor, organization)}
        person = User.objects.filter(pk=data["person"]).first() if data["person"] in allowed else None
        if person is None:
            raise ValidationFailed(
                "Person not found.", message_bn="ব্যক্তিকে পাওয়া যায়নি।",
                details=[{"field": "person", "code": "not_found", "message": "Person not found."}],
            )  # fmt: skip
        row = services_acting.name_acting(
            actor, office, data["post"], person,
            starts_on=data["starts_on"], ends_on=data["ends_on"], reason=data["reason"],
        )  # fmt: skip
        return Response(acting_data([row], actor)[0], status=status.HTTP_201_CREATED)


class ActingOptionsView(APIView):
    """What the form offers: the posts the caller may name somebody for, and the people they may name."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": ACTING}

    @extend_schema(responses=dict)
    def get(self, request: Request) -> Response:
        organization, actor = current_organization(request), _actor(request)
        posts = services_acting.posts_to_name(actor, organization)
        return Response(
            {
                "posts": [
                    {"office": p.office.key, "office_name_bn": p.office.name_bn, "office_name_en": p.office.name_en,
                     "post": p.post}
                    for p in posts
                ],
                "people": [
                    {"id": str(e.user_id), "name_bn": e.name_bn, "name_en": e.name_en,
                     "designation_bn": e.designation.name_bn, "designation_en": e.designation.name_en,
                     "office_name_bn": e.office.name_bn, "office_name_en": e.office.name_en}
                    for e in (services_acting.candidates(actor, organization) if posts else [])
                ],
            }
        )  # fmt: skip


class ActingEndView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": ACTING}

    @extend_schema(request=None, responses=ActingSerializer)
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        actor = _actor(request)
        row = services_acting.end_acting(actor, current_organization(request), pk)
        return Response(acting_data([row], actor)[0])


class OfficeLiveView(APIView):
    """`GET`: what is ready and what is missing. `POST`: turn the store live (Admin)."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": MANAGE, "post": MANAGE}

    @extend_schema(responses=ReadinessSerializer)
    def get(self, request: Request, key: str) -> Response:
        office = selectors.visible_office_or_404(_actor(request), current_organization(request), key, MANAGE)
        return Response(_ready(office))

    @extend_schema(request=None, responses=ReadinessSerializer)
    def post(self, request: Request, key: str) -> Response:
        office = selectors.visible_office_or_404(_actor(request), current_organization(request), key, MANAGE)
        return Response(_ready(golive.go_live(office, actor=_actor(request))))


def _ready(office: golive.Office) -> object:
    data = {"status": office.status, "live_since": office.live_since, "checks": golive.readiness(office)}
    return ReadinessSerializer(data).data
