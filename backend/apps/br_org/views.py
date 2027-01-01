"""br_org: thin DRF views. Every office-bound view reads scope through `selectors` (office_qs and friends) with the
permission code it enforces; an office outside that scope is a 404 (AGENTS.md office-scope rule)."""

from __future__ import annotations

from typing import Any, cast

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.accounts.models import User
from core.common.exceptions import NotFoundError, ValidationFailed
from core.organizations.context import current_organization
from core.rbac.api.permissions import ANY_MEMBER, RequiresPermission

from . import selectors, services
from .models import BrRoleProfile, Office, OfficeLevel, OfficeRoleTemplate
from .serializers import (
    BrConfigSerializer,
    OfficeCreateSerializer,
    OfficeSerializer,
    OfficeUpdateSerializer,
    RoleSerializer,
    RoleWriteSerializer,
)

VIEW, MANAGE, ROLES = "br.org.view", "br.org.manage", "br.roles.manage"


def _actor(request: Request) -> User:
    return cast(User, request.user)


def _data(serializer_class: type[Any], request: Request, *, partial: bool = False) -> dict[str, Any]:
    serializer = serializer_class(data=request.data, partial=partial)
    serializer.is_valid(raise_exception=True)
    return dict(serializer.validated_data)


class BrConfigView(APIView):
    """Any signed-in user. Core requires every /api/v1 route to be authenticated. Holds no office data."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=BrConfigSerializer)
    def get(self, request: Request) -> Response:
        return Response(BrConfigSerializer(selectors.get_public_config()).data)


def _node(node: selectors.OfficeNode, role_counts: dict[Any, int], holders: dict[Any, int]) -> dict[str, Any]:
    data = dict(OfficeSerializer(node.office).data)
    data["roles_count"] = role_counts.get(node.office.pk, 0)
    data["level_name_bn"] = node.office.level.name_bn
    data["level_name_en"] = node.office.level.name_en
    data["level_rank"] = node.office.level.rank
    data["band_color"] = node.office.level.band_color
    data["node_color"] = node.office.level.node_color
    data["holders_count"] = holders.get(node.office.pk, 0)
    data["children"] = [_node(child, role_counts, holders) for child in node.children]
    return data


class OfficeTreeView(APIView):
    """The organogram, limited to the offices the caller's `br.org.view` scope reaches."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}

    @extend_schema(responses=OfficeSerializer(many=True))
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        allowed = selectors.office_qs(_actor(request), organization, VIEW).values_list("pk", flat=True)
        roots = selectors.office_tree(organization.pk, list(allowed))
        counts = selectors.role_counts(organization.pk)
        holders = selectors.holder_counts(organization.pk)
        return Response([_node(root, counts, holders) for root in roots])


class OfficeListView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": MANAGE}

    @extend_schema(request=OfficeCreateSerializer, responses=OfficeSerializer)
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        actor = _actor(request)
        data = _data(OfficeCreateSerializer, request)
        level = OfficeLevel.objects.filter(code=data.pop("level")).first()
        if level is None:
            raise ValidationFailed(
                "Unknown office level.", message_bn="অজানা অফিস স্তর।",
                details=[{"field": "level", "code": "not_found", "message": "Unknown office level."}],
            )  # fmt: skip
        parent_key = data.pop("parent", None)
        if parent_key:
            parent = selectors.visible_office_or_404(actor, organization, parent_key, MANAGE)
        elif selectors.user_scope(actor, organization, MANAGE).everything:
            parent = None
        else:
            raise NotFoundError()  # only a person who reaches everything can add a top-level office
        office = services.create_office(level=level, parent=parent, actor=actor, **data)
        services.announce_office_created(office, actor)
        return Response(OfficeSerializer(office).data, status=status.HTTP_201_CREATED)


class OfficeDetailView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW, "patch": MANAGE}

    @extend_schema(responses=OfficeSerializer)
    def get(self, request: Request, key: str) -> Response:
        office = selectors.visible_office_or_404(_actor(request), current_organization(request), key, VIEW)
        return Response(OfficeSerializer(office).data)

    @extend_schema(request=OfficeUpdateSerializer, responses=OfficeSerializer)
    def patch(self, request: Request, key: str) -> Response:
        organization = current_organization(request)
        actor = _actor(request)
        office = selectors.visible_office_or_404(actor, organization, key, MANAGE)
        data = _data(OfficeUpdateSerializer, request, partial=True)
        parent_key = data.pop("parent", None)
        parent = selectors.visible_office_or_404(actor, organization, parent_key, MANAGE) if parent_key else None
        office = services.change_office(office, parent=parent, actor=actor, **data)
        return Response(OfficeSerializer(office).data)


def _offices_by_key(actor: User, organization: Any, keys: list[str]) -> list[Office]:
    """Offices the caller may name in a scope rule: each must be in their `br.roles.manage` reach."""
    return [selectors.visible_office_or_404(actor, organization, key, ROLES) for key in keys]


class RoleTemplatePostsView(APIView):
    """The posts the role templates define (for the New role dialog and the notification matrix) (D-BR-062)."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": ROLES}

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response(selectors.template_posts())


class AllRolesView(APIView):
    """The roles of every office the caller may manage roles in, one list (1.6, D-BR-060)."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": ROLES}

    @extend_schema(responses=RoleSerializer(many=True))
    def get(self, request: Request) -> Response:
        offices = selectors.office_qs(_actor(request), current_organization(request), ROLES)
        profiles = (
            BrRoleProfile.objects.filter(office__in=offices)
            .select_related("role", "office")
            .order_by("office__key", "role__code")
        )
        return Response(RoleSerializer(profiles, many=True).data)


class OfficeRolesView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": ROLES, "post": ROLES}

    @extend_schema(responses=RoleSerializer(many=True))
    def get(self, request: Request, key: str) -> Response:
        office = selectors.visible_office_or_404(_actor(request), current_organization(request), key, ROLES)
        profiles = office.role_profiles.select_related("role", "office").order_by("role__code")
        return Response(RoleSerializer(profiles, many=True).data)

    @extend_schema(request=RoleWriteSerializer, responses=RoleSerializer)
    def post(self, request: Request, key: str) -> Response:
        organization = current_organization(request)
        actor = _actor(request)
        office = selectors.visible_office_or_404(actor, organization, key, ROLES)
        data = _data(RoleWriteSerializer, request)
        template_post = data.pop("template", None)
        extras = _offices_by_key(actor, organization, data.pop("extra_offices", []))
        excluded = _offices_by_key(actor, organization, data.pop("excluded_offices", []))
        template = None
        if template_post:
            template = OfficeRoleTemplate.objects.filter(level=office.level, post=template_post, is_active=True).first()
            if template is None:
                raise NotFoundError()
        profile = services.create_role_for_office(
            office, post=data.pop("post", template_post or ""), template=template, actor=actor, **data
        )
        if extras or excluded:
            profile = services.update_role_profile(
                profile, actor=actor, extra_offices=extras, excluded_offices=excluded
            )
        return Response(RoleSerializer(profile).data, status=status.HTTP_201_CREATED)


class OfficeRoleDetailView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": ROLES, "patch": ROLES}

    def _profile(self, request: Request, key: str, role_code: str) -> tuple[BrRoleProfile, Office]:
        office = selectors.visible_office_or_404(_actor(request), current_organization(request), key, ROLES)
        profile = office.role_profiles.select_related("role", "office").filter(role__code=role_code).first()
        if profile is None:
            raise NotFoundError()
        return profile, office

    @extend_schema(responses=RoleSerializer)
    def get(self, request: Request, key: str, role_code: str) -> Response:
        profile, _office = self._profile(request, key, role_code)
        return Response(RoleSerializer(profile).data)

    @extend_schema(request=RoleWriteSerializer, responses=RoleSerializer)
    def patch(self, request: Request, key: str, role_code: str) -> Response:
        organization = current_organization(request)
        actor = _actor(request)
        profile, _office = self._profile(request, key, role_code)
        data = _data(RoleWriteSerializer, request, partial=True)
        for forbidden in ("template", "post"):
            data.pop(forbidden, None)
        for field in ("extra_offices", "excluded_offices"):
            if field in data:
                data[field] = _offices_by_key(actor, organization, data[field])
        profile = services.update_role_profile(profile, actor=actor, **data)
        return Response(RoleSerializer(profile).data)


class MyScopeView(APIView):
    """Who the caller is in BR terms: the stores they can see, their roles with each role's dashboard type, the
    dashboard they land on and whether the demo bar shows. The browser never works any of this out itself."""

    permission_classes = [RequiresPermission]
    required_permission = ANY_MEMBER

    @extend_schema(responses=dict)
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        user = _actor(request)
        stores = selectors.user_offices(user, organization)
        profiles = selectors.user_profiles(user, organization)
        return Response(
            {
                "offices": [
                    {
                        "key": o.key,
                        "display_code": o.display_code,
                        "name_bn": o.name_bn,
                        "name_en": o.name_en,
                        "status": o.status,
                        "level": o.level.code,
                    }
                    for o in stores
                ],
                "everything": selectors.user_scope(user, organization).everything,
                "dashboard_type": selectors.user_dashboard_type(user, organization),
                "dashboard_types": selectors.user_dashboard_types(user, organization),
                "roles": [
                    {
                        "code": p.role.code,
                        "name_en": p.role.name_en,
                        "name_bn": p.role.name_bn,
                        "post": p.post,
                        "office": p.office.key,
                        "office_name_bn": p.office.name_bn,
                        "office_name_en": p.office.name_en,
                        "role_type": p.role_type,
                        "dashboard_type": p.dashboard_type,
                        "own_records_only": p.own_records_only,
                        "map_view": p.map_view,
                        "map_edit": p.map_edit,
                    }
                    for p in profiles
                ],
                "title": selectors.user_title(user, organization),
                "person": selectors.user_person(user, organization),
                "demo_mode": selectors.get_public_config()["demo_mode"],
            }
        )
