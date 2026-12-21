"""One more permission rule: a view may accept any of several permission codes (HRM: `br.hrm.manage` or the narrower
`br.hrm.manage_own`). The scope the view then works with is the union of what those codes reach."""

from __future__ import annotations

from rest_framework.request import Request
from rest_framework.views import APIView

from core.organizations.context import attach_organization
from core.rbac import selectors
from core.rbac.api.permissions import RequiresPermission, required_code
from core.rbac.scope import NO_ACCESS, Scope


class RequiresAnyPermission(RequiresPermission):
    """`required_permission` maps a method to a code or to a tuple of codes (any one is enough)."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        if not (request.user and request.user.is_authenticated):
            return False
        organization = attach_organization(request)
        known, code = required_code(view, request)
        if not known or code is None:
            return False
        codes = (code,) if isinstance(code, str) else tuple(code)
        scope: Scope = NO_ACCESS
        for each in codes:
            scope = scope.union(selectors.effective_scope(request.user, organization, each))  # type: ignore[arg-type]
        request.scope = scope  # type: ignore[attr-defined]
        return scope.granted
