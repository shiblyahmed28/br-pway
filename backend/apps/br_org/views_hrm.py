"""Mini HRM API (1.4): designations, employees, sections, gangs and logins. Reading and editing employees, sections
and gangs needs `br.hrm.manage` or `br.hrm.manage_own`, limited to the offices that scope reaches (an object outside it
is a 404). Designations are shared data: any HRM holder reads, only `br.hrm.manage` writes. Logins need `br.hrm.manage`.
"""

from __future__ import annotations

import uuid
from typing import Any, cast

from django.db.models import Q, QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.accounts.models import User
from core.common.api.pagination import PagePagination
from core.common.exceptions import NotFoundError, ValidationFailed
from core.organizations.context import current_organization
from core.rbac.models import RoleAssignment

from . import selectors, services_hrm, services_pictures
from .api_permissions import RequiresAnyPermission
from .models import BrRoleProfile, Designation, Employee, Gang, Office
from .serializers_hrm import (
    DesignationSerializer,
    DesignationWriteSerializer,
    EmployeeSerializer,
    EmployeeWriteSerializer,
    GangSerializer,
    GangWriteSerializer,
    LoginCreateSerializer,
    LoginRolesSerializer,
    SectionSerializer,
    SectionWriteSerializer,
)

MANAGE, OWN = selectors.HRM_MANAGE, selectors.HRM_OWN
EITHER = (MANAGE, OWN)


def _actor(request: Request) -> User:
    return cast(User, request.user)


def _data(serializer_class: type[Any], request: Request, *, partial: bool = False) -> dict[str, Any]:
    serializer = serializer_class(data=request.data, partial=partial)
    serializer.is_valid(raise_exception=True)
    return dict(serializer.validated_data)


def _page(request: Request, queryset: QuerySet[Any], serializer_class: type[Any], **context: Any) -> Response:
    paginator = PagePagination()
    rows = paginator.paginate_queryset(queryset, request)
    return paginator.get_paginated_response(serializer_class(rows, many=True, context=context).data)


def _one(queryset: QuerySet[Any], pk: uuid.UUID) -> Any:
    row = queryset.filter(pk=pk).first()
    if row is None:
        raise NotFoundError()
    return row


def _designation(organization: Any, code: str) -> Designation:
    row = Designation.objects.for_org(organization).filter(code=code.upper()).first()
    if row is None:
        raise NotFoundError()
    return row


def _gang_in(office: Office, number: str | None) -> Gang | None:
    if not number:
        return None
    gang = Gang.objects.filter(office=office, number=services_hrm._gang_number(number)).first()
    if gang is None:
        raise NotFoundError()
    return gang


# ---------------------------------------------------------------- designations
class DesignationListView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"get": EITHER, "post": MANAGE}

    @extend_schema(responses=DesignationSerializer(many=True))
    def get(self, request: Request) -> Response:
        queryset = Designation.objects.for_org(current_organization(request))
        if request.query_params.get("active") == "1":
            queryset = queryset.filter(is_active=True)
        return _page(request, queryset, DesignationSerializer)

    @extend_schema(request=DesignationWriteSerializer, responses=DesignationSerializer)
    def post(self, request: Request) -> Response:
        data = _data(DesignationWriteSerializer, request)
        row = services_hrm.create_designation(
            code=data.get("code", ""), name_bn=data.get("name_bn", ""), name_en=data.get("name_en", ""),
            staff_type=data.get("staff_type", "OTHER"), sort=data.get("sort", 0), actor=_actor(request),
            organization=current_organization(request),
        )  # fmt: skip
        return Response(DesignationSerializer(row).data, status=status.HTTP_201_CREATED)


class DesignationDetailView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"get": EITHER, "patch": MANAGE}

    @extend_schema(responses=DesignationSerializer)
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        row = _one(Designation.objects.for_org(current_organization(request)), pk)
        return Response(DesignationSerializer(row).data)

    @extend_schema(request=DesignationWriteSerializer, responses=DesignationSerializer)
    def patch(self, request: Request, pk: uuid.UUID) -> Response:
        row = _one(Designation.objects.for_org(current_organization(request)), pk)
        data = _data(DesignationWriteSerializer, request, partial=True)
        return Response(DesignationSerializer(services_hrm.update_designation(row, actor=_actor(request), **data)).data)


# ---------------------------------------------------------------- employees
class EmployeeListView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"get": EITHER, "post": EITHER}

    @extend_schema(responses=EmployeeSerializer(many=True))
    def get(self, request: Request) -> Response:
        queryset = selectors.employees_qs(_actor(request), current_organization(request))
        params = request.query_params
        if params.get("office"):
            queryset = queryset.filter(office__key=params["office"])
        if params.get("gang"):
            queryset = queryset.filter(gang__number=params["gang"])
        if params.get("designation"):
            queryset = queryset.filter(designation__code=params["designation"].upper())
        if params.get("active") in ("0", "1"):
            queryset = queryset.filter(is_active=params["active"] == "1")
        if params.get("q"):
            q = params["q"].strip()
            queryset = queryset.filter(
                Q(name_en__icontains=q) | Q(name_bn__icontains=q) | Q(mobile__contains=q.lstrip("+"))
                | Q(employee_no__icontains=q) | Q(email__icontains=q)
            )  # fmt: skip
        if params.get("role_type"):
            holders = RoleAssignment.objects.filter(
                is_active=True, br_acting__isnull=True, role__br_profile__role_type=params["role_type"].upper()
            ).values("user_id")
            queryset = queryset.filter(user_id__in=holders)
        if params.get("login") in ("0", "1"):
            queryset = queryset.filter(user__isnull=params["login"] == "0")
        paginator = PagePagination()
        rows = paginator.paginate_queryset(queryset.order_by("name_en", "employee_no"), request) or []
        roles = selectors.roles_by_user([e.user_id for e in rows if e.user_id])
        return paginator.get_paginated_response(
            EmployeeSerializer(rows, many=True, context={"roles_by_user": roles}).data
        )

    @extend_schema(request=EmployeeWriteSerializer, responses=EmployeeSerializer)
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        actor = _actor(request)
        data = _data(EmployeeWriteSerializer, request)
        office = selectors.hrm_office_or_404(actor, organization, data.pop("office", ""))
        designation = _designation(organization, data.pop("designation", ""))
        gang = _gang_in(office, data.pop("gang", None))
        data.pop("is_active", None)
        employee = services_hrm.create_employee(
            designation=designation, office=office, gang=gang, actor=actor, name_bn=data.pop("name_bn", ""),
            name_en=data.pop("name_en", ""), **data,
        )  # fmt: skip
        return Response(EmployeeSerializer(employee).data, status=status.HTTP_201_CREATED)


class EmployeeDetailView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"get": EITHER, "patch": EITHER}

    @extend_schema(responses=EmployeeSerializer)
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        employee = _one(selectors.employees_qs(_actor(request), current_organization(request)), pk)
        return Response(EmployeeSerializer(employee).data)

    @extend_schema(request=EmployeeWriteSerializer, responses=EmployeeSerializer)
    def patch(self, request: Request, pk: uuid.UUID) -> Response:
        organization = current_organization(request)
        actor = _actor(request)
        employee = _one(selectors.employees_qs(actor, organization), pk)
        data = _data(EmployeeWriteSerializer, request, partial=True)
        active = data.pop("is_active", None)
        if "office" in data:
            data["office"] = selectors.hrm_office_or_404(actor, organization, data["office"])
        if "designation" in data:
            data["designation"] = _designation(organization, data["designation"])
        if "gang" in data:
            data["gang"] = _gang_in(data.get("office") or employee.office, data["gang"])
        if data:
            employee = services_hrm.update_employee(employee, actor=actor, **data)
        if active is not None:
            employee = services_hrm.set_employee_active(employee, active, actor=actor)
        return Response(EmployeeSerializer(employee).data)


class EmployeePictureView(APIView):
    """The photo or the signature of one person (needs `br.hrm.manage`)."""

    permission_classes = [RequiresAnyPermission]
    required_permission = {"post": (MANAGE,), "delete": (MANAGE,)}
    parser_classes = [MultiPartParser]

    def _employee(self, request: Request, pk: uuid.UUID, kind: str) -> Employee:
        if kind not in services_pictures.KINDS:
            raise NotFoundError()
        return cast(Employee, _one(selectors.employees_qs(_actor(request), current_organization(request)), pk))

    @extend_schema(request={"multipart/form-data": {"type": "object"}}, responses=EmployeeSerializer)
    def post(self, request: Request, pk: uuid.UUID, kind: str) -> Response:
        employee = self._employee(request, pk, kind)
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationFailed(
                "Choose a picture.", message_bn="একটি ছবি দিন।",
                details=[{"field": "file", "code": "required", "message": "Choose a picture."}],
            )  # fmt: skip
        services_pictures.set_picture(_actor(request), current_organization(request), employee, kind, upload)
        return Response(EmployeeSerializer(employee).data)

    @extend_schema(responses=EmployeeSerializer)
    def delete(self, request: Request, pk: uuid.UUID, kind: str) -> Response:
        employee = self._employee(request, pk, kind)
        services_pictures.clear_picture(_actor(request), current_organization(request), employee, kind)
        return Response(EmployeeSerializer(employee).data)


# ---------------------------------------------------------------- sections and gangs
class SectionListView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"get": EITHER, "post": EITHER}

    @extend_schema(responses=SectionSerializer(many=True))
    def get(self, request: Request) -> Response:
        queryset = selectors.sections_qs(_actor(request), current_organization(request))
        if request.query_params.get("office"):
            queryset = queryset.filter(office__key=request.query_params["office"])
        return _page(request, queryset, SectionSerializer)

    @extend_schema(request=SectionWriteSerializer, responses=SectionSerializer)
    def post(self, request: Request) -> Response:
        actor = _actor(request)
        data = _data(SectionWriteSerializer, request)
        office = selectors.hrm_office_or_404(actor, current_organization(request), data.pop("office", ""))
        data.pop("is_active", None)
        section = services_hrm.create_section(
            office=office, name_bn=data.pop("name_bn", ""), name_en=data.pop("name_en", ""), actor=actor, **data
        )
        return Response(SectionSerializer(section).data, status=status.HTTP_201_CREATED)


class SectionDetailView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"get": EITHER, "patch": EITHER}

    @extend_schema(responses=SectionSerializer)
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return Response(
            SectionSerializer(_one(selectors.sections_qs(_actor(request), current_organization(request)), pk)).data
        )

    @extend_schema(request=SectionWriteSerializer, responses=SectionSerializer)
    def patch(self, request: Request, pk: uuid.UUID) -> Response:
        actor = _actor(request)
        section = _one(selectors.sections_qs(actor, current_organization(request)), pk)
        data = _data(SectionWriteSerializer, request, partial=True)
        data.pop("office", None)
        return Response(SectionSerializer(services_hrm.update_section(section, actor=actor, **data)).data)


class GangListView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"get": EITHER, "post": EITHER}

    @extend_schema(responses=GangSerializer(many=True))
    def get(self, request: Request) -> Response:
        queryset = selectors.gangs_qs(_actor(request), current_organization(request))
        params = request.query_params
        if params.get("office"):
            queryset = queryset.filter(office__key=params["office"])
        if params.get("section"):
            queryset = queryset.filter(section_id=params["section"])
        return _page(request, queryset, GangSerializer)

    @extend_schema(request=GangWriteSerializer, responses=GangSerializer)
    def post(self, request: Request) -> Response:
        actor = _actor(request)
        data = _data(GangWriteSerializer, request)
        section = _one(
            selectors.sections_qs(actor, current_organization(request)), data.pop("section", None) or uuid.UUID(int=0)
        )
        data.pop("is_active", None)
        gang = services_hrm.create_gang(section=section, number=data.pop("number", ""), actor=actor, **data)
        return Response(GangSerializer(gang).data, status=status.HTTP_201_CREATED)


class GangDetailView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"get": EITHER, "patch": EITHER}

    @extend_schema(responses=GangSerializer)
    def get(self, request: Request, pk: uuid.UUID) -> Response:
        return Response(
            GangSerializer(_one(selectors.gangs_qs(_actor(request), current_organization(request)), pk)).data
        )

    @extend_schema(request=GangWriteSerializer, responses=GangSerializer)
    def patch(self, request: Request, pk: uuid.UUID) -> Response:
        organization = current_organization(request)
        actor = _actor(request)
        gang = _one(selectors.gangs_qs(actor, organization), pk)
        data = _data(GangWriteSerializer, request, partial=True)
        data.pop("number", None)
        if "section" in data:
            data["section"] = _one(selectors.sections_qs(actor, organization), data["section"])
        return Response(GangSerializer(services_hrm.update_gang(gang, actor=actor, **data)).data)


# ---------------------------------------------------------------- logins
def _manage_offices(request: Request) -> QuerySet[Office]:
    """Offices `br.hrm.manage` itself reaches (a login is not for `manage_own` holders)."""
    return selectors.offices_in_scope(
        current_organization(request), selectors.user_scope(_actor(request), current_organization(request), MANAGE)
    )


def _login_employee(request: Request, user_id: uuid.UUID) -> Employee:
    employee = (
        Employee.objects.filter(
            organization=current_organization(request), user_id=user_id, office__in=_manage_offices(request)
        )
        .select_related("office", "user", "organization")
        .first()
    )
    if employee is None:
        raise NotFoundError()
    return employee


def _profiles(organization: Any, offices: QuerySet[Office], roles: list[str]) -> list[BrRoleProfile]:
    codes = list(dict.fromkeys(roles))
    found = list(
        BrRoleProfile.objects.filter(
            role__code__in=codes, role__organization=organization, office__in=offices
        ).select_related("role", "office")
    )
    if len(found) != len(codes):
        raise NotFoundError()
    return found


class UserCreateView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"post": MANAGE}

    @extend_schema(request=LoginCreateSerializer, responses=dict)
    def post(self, request: Request) -> Response:
        organization = current_organization(request)
        data = _data(LoginCreateSerializer, request)
        offices = _manage_offices(request)
        employee = (
            Employee.objects.filter(organization=organization, pk=data["employee"], office__in=offices)
            .select_related("office", "organization", "user")
            .first()
        )
        if employee is None:
            raise NotFoundError()
        profiles = _profiles(organization, offices, data["roles"])
        result = services_hrm.create_login(employee, profiles, actor=_actor(request))
        return Response(
            {"user_id": result.user.pk, "username": result.user.username, "link_sent": result.link_sent},
            status=status.HTTP_201_CREATED,
        )


class UserResetView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"post": MANAGE}

    @extend_schema(request=None, responses=dict)
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        employee = _login_employee(request, pk)
        sent = services_hrm.reset_login(employee.user, actor=_actor(request))  # type: ignore[arg-type]
        return Response({"link_sent": sent})


class UserDeactivateView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"post": MANAGE}

    @extend_schema(request=None, responses=dict)
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        employee = _login_employee(request, pk)
        user = services_hrm.deactivate_login(employee, actor=_actor(request))
        return Response({"user_id": user.pk, "is_active": user.is_active})


class UserActivateView(APIView):
    permission_classes = [RequiresAnyPermission]
    required_permission = {"post": MANAGE}

    @extend_schema(request=None, responses=dict)
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        user = services_hrm.activate_login(_login_employee(request, pk), actor=_actor(request))
        return Response({"user_id": user.pk, "is_active": user.is_active})


class UserRolesView(APIView):
    """The office roles of a person who has a login: the list sent replaces the one held (D-BR-109)."""

    permission_classes = [RequiresAnyPermission]
    required_permission = {"put": MANAGE}

    @extend_schema(request=LoginRolesSerializer, responses=dict)
    def put(self, request: Request, pk: uuid.UUID) -> Response:
        employee, offices = _login_employee(request, pk), _manage_offices(request)
        profiles = _profiles(current_organization(request), offices, _data(LoginRolesSerializer, request)["roles"])
        roles = services_hrm.change_roles(employee, profiles, reach=offices, actor=_actor(request))
        return Response({"roles": roles})
