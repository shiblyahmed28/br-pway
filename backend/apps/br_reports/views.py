"""br_reports: thin DRF views. The papers (6.1) are scoped by office; the verification page is public."""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Q
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotAuthenticated
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.br_org import selectors as org_selectors
from apps.br_store.models import BrIssueInfo
from apps.br_transfer.models import TransferOrderInfo
from core.common.exceptions import NotFoundError
from core.organizations.context import current_organization
from core.rbac.api.permissions import RequiresPermission

from . import challan

VIEW = "br.reports.view"


def _verify_url(request: Request, number: str) -> str:
    return request.build_absolute_uri(f"/api/v1/br/verify/challan/{challan.verification_code(number)}/")


def _paper(request: Request, data: dict[str, Any]) -> HttpResponse:
    if not data["number"]:
        raise NotFoundError("This document has no number yet.")  # nothing is printed before the challan number is given
    response = HttpResponse(challan.pdf(data, _verify_url(request, data["number"])), content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{data["kind"]}-{data["number"].replace("/", "-")}.pdf"'
    return response


class IssueChallanView(APIView):
    """The challan of one issue (a BR issue document), as a Bangla PDF. Another office's issue is 404."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}

    @extend_schema(responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    def get(self, request: Request, pk: uuid.UUID) -> HttpResponse:
        organization = current_organization(request)
        offices = org_selectors.office_qs(request.user, organization, VIEW)  # type: ignore[arg-type]
        info = (
            BrIssueInfo.objects.filter(organization=organization, office__in=offices)
            .filter(Q(pk=pk) | Q(document_id=pk))
            .select_related("office", "employee__designation", "gang", "work_type", "document")
            .first()
        )
        if info is None:
            raise NotFoundError("Issue not found.")
        return _paper(request, challan.challan_for_issue(info))


class TransferPaperView(APIView):
    """The challan (`kind=challan`) or the gate pass (`kind=gate_pass`) of one transfer, as a Bangla PDF. Visible to the
    source and the destination store; any other office gets 404."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}

    @extend_schema(responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    def get(self, request: Request, pk: uuid.UUID, kind: str) -> HttpResponse:
        organization = current_organization(request)
        offices = org_selectors.office_qs(request.user, organization, VIEW)  # type: ignore[arg-type]
        info = (
            TransferOrderInfo.objects.filter(organization=organization, pk=pk)
            .filter(source__in=offices)
            .select_related("source", "destination", "item__base_uom", "pool", "grade", "carrier__designation")
            .first()
        ) or (
            TransferOrderInfo.objects.filter(organization=organization, pk=pk, destination__in=offices)
            .select_related("source", "destination", "item__base_uom", "pool", "grade", "carrier__designation")
            .first()
        )
        if info is None:
            raise NotFoundError("Transfer not found.")
        return _paper(request, challan.challan_for_transfer(info, "gate_pass" if kind == "gate-pass" else "challan"))


class VerifyChallanView(APIView):
    """Public: what anyone with the QR code sees about a challan (number, date, offices, item count). The code is the
    credential, like a signed download link: with a wrong hash an anonymous caller gets 401 (a signed-in one 404)."""

    permission_classes = [AllowAny]

    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        super().initial(request, *args, **kwargs)
        try:
            self.number = challan.number_of(str(kwargs.get("code", "")))
        except NotFoundError:
            if request.user and request.user.is_authenticated:
                raise  # a signed-in person gets the plain 404
            raise NotAuthenticated("This code does not open a challan.") from None
        if request.method != "GET" and not (request.user and request.user.is_authenticated):
            raise NotAuthenticated("This page is only read.")

    @extend_schema(responses={(200, "text/html"): OpenApiTypes.STR}, auth=[])
    def get(self, request: Request, code: str) -> HttpResponse:
        data = challan.lookup(self.number)
        return HttpResponse(challan.verify_page(data), content_type="text/html; charset=utf-8")
