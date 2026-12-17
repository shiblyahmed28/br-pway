"""Permission classes for organization-scoped endpoints.

Until the RBAC engine exists (1.4) the rule is: members read, only a super admin writes.
FUTURE(1.4): replaced by permission codes (`orgs.organization.manage`, `orgs.unit.manage`) checked in scope.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request

from core.rbac.registry import PermissionDef, register

from .context import attach_organization

register(
    "organizations",
    PermissionDef("orgs.organization.manage", "Manage organizations", "প্রতিষ্ঠান ব্যবস্থাপনা", sensitive=True),
    PermissionDef("orgs.unit.manage", "Manage organization units and cost centres", "সাংগঠনিক ইউনিট ব্যবস্থাপনা"),
)

if TYPE_CHECKING:
    from rest_framework.views import APIView


def _is_super_admin(request: Request) -> bool:
    return bool(request.user and request.user.is_authenticated and getattr(request.user, "is_super_admin", False))


class IsOrganizationMember(BasePermission):
    """Authenticated, and `X-Organization-Id` (or the default membership) names an organization the user belongs to."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        if not (request.user and request.user.is_authenticated):
            return False
        attach_organization(request)  # raises 403 organization_forbidden
        return True


class MemberReadSuperAdminWrite(IsOrganizationMember):
    # FUTURE(1.4): replace the super-admin check with the permission code of the endpoint.
    def has_permission(self, request: Request, view: APIView) -> bool:
        if not super().has_permission(request, view):
            return False
        return request.method in SAFE_METHODS or _is_super_admin(request)


class AuthenticatedReadSuperAdminWrite(BasePermission):
    """For `/organizations/` itself: no organization header needed (the organization is the object)."""

    # FUTURE(1.4): `orgs.organization.manage`.
    def has_permission(self, request: Request, view: APIView) -> bool:
        if not (request.user and request.user.is_authenticated):
            return False
        return request.method in SAFE_METHODS or _is_super_admin(request)
