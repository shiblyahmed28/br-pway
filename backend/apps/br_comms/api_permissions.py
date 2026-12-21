"""The mock outbox is a developer page: open to every signed-in member while `BR_DEMO_MODE` is on (that is its
purpose: show the OTP the "phone" received), otherwise only for `br.notify.log`."""

from __future__ import annotations

from django.conf import settings
from rest_framework.request import Request
from rest_framework.views import APIView

from core.organizations.context import attach_organization
from core.rbac.api.permissions import RequiresPermission
from core.rbac.scope import EVERYTHING


class DemoOrNotifyLog(RequiresPermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        if getattr(settings, "BR_DEMO_MODE", False):
            if not (request.user and request.user.is_authenticated):
                return False
            attach_organization(request)
            request.scope = EVERYTHING  # type: ignore[attr-defined]  # the page shows system rows, not office data
            return True
        return super().has_permission(request, view)
