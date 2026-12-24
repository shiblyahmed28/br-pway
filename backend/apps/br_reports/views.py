# ruff: noqa: E501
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
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.br_org import selectors as org_selectors
from apps.br_store.models import BrIssueInfo, BrReqIssue
from apps.br_transfer.models import TransferOrderInfo
from core.common.exceptions import NotFoundError, ValidationFailed
from core.organizations.context import current_organization
from core.rbac.api.permissions import RequiresPermission

from . import bre1730, bre_render, catalogue, challan, export, services_catalogue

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
        if info is None:  # an issue against a requisition: the id of its `BrReqIssue`
            made = (
                BrReqIssue.objects.filter(organization=organization, pk=pk, requisition__br_req__office__in=offices)
                .select_related("organization", "issue__transaction", "requisition__br_req__office")
                .first()
            )
            if made is not None:
                return _paper(request, challan.challan_for_req_issue(made))
            raise NotFoundError("Issue not found.")
        return _paper(request, challan.challan_for_issue(info))


class TransferPaperView(APIView):
    """The challan (`kind=challan`) or the gate pass (`kind=gate_pass`) of one transfer, as a Bangla PDF. Visible to the
    source and the destination store; any other office gets 404."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}

    @extend_schema(responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    def get(self, request: Request, pk: uuid.UUID, kind: str) -> HttpResponse:
        if kind not in ("challan", "gate-pass"):
            raise NotFoundError("Unknown paper.")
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
        if self.number.startswith("BRE1730-"):  # the code printed on a monthly return
            return HttpResponse(bre_render.verify_page(self.number), content_type="text/html; charset=utf-8")
        data = challan.lookup(self.number)
        return HttpResponse(challan.verify_page(data), content_type="text/html; charset=utf-8")


class Bre1730View(APIView):
    """The B.R.E/1730 of one store for one month: `?office=<key>&month=YYYY-MM&fmt=json|pdf|xlsx`. A store outside the
    caller's reach is 404."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}

    @extend_schema(responses={200: OpenApiTypes.OBJECT, (200, "application/pdf"): OpenApiTypes.BINARY})
    def get(self, request: Request) -> Any:
        organization = current_organization(request)
        offices = org_selectors.office_qs(request.user, organization, VIEW)  # type: ignore[arg-type]
        office = offices.filter(key=request.query_params.get("office", ""), warehouse__isnull=False).first()
        if office is None:
            raise NotFoundError("Store not found.")
        try:
            year, month = (int(x) for x in request.query_params.get("month", "").split("-"))
            if not 2000 <= year <= 2100:
                raise ValueError(year)
            ret = bre1730.build_return(office, year, month)
        except (ValueError, OverflowError):
            raise ValidationFailed("`month` must be YYYY-MM.", message_bn="`month` হবে YYYY-MM।") from None
        fmt = request.query_params.get("fmt", "json")
        if fmt == "pdf":
            kind, data = "application/pdf", bre_render.pdf(ret)
        elif fmt == "xlsx":
            kind, data = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", bre_render.xlsx(ret)
        else:
            return Response(bre1730.as_dict(ret))
        response = HttpResponse(data, content_type=kind)
        response["Content-Disposition"] = f'attachment; filename="{bre_render.file_name(ret, fmt)}"'
        return response


class ReportCatalogueView(APIView):
    """The reports the caller may open, grouped as the screen shows them."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        from core.rbac.selectors import has_permission  # the caller's own permission set

        organization = current_organization(request)
        rows = [
            {
                "code": r.code, "group": r.group, "name_bn": r.name_bn, "name_en": r.name_en, "desc_bn": r.desc_bn,
                "desc_en": r.desc_en, "filters": list(r.filters), "formats": list(r.formats),
            }
            for r in catalogue.visible(request.user, organization, lambda p: has_permission(request.user, organization, p))  # type: ignore[arg-type]
        ]  # fmt: skip
        stores = (
            org_selectors.office_qs(request.user, organization, VIEW)  # type: ignore[arg-type]
            .filter(warehouse__isnull=False)
            .order_by("key")
        )  # the store filter: every store in the caller's reach, not only those they may issue from
        from apps.inventory.models import StockGrade, StockPool

        def dims(model: Any) -> list[dict[str, str]]:  # pool and grade choices come from the master data
            return [
                {"code": d.code, "name_bn": d.name_bn or d.name_en, "name_en": d.name_en}
                for d in model.objects.for_org(organization).filter(is_active=True)
            ]

        return Response(
            {
                "groups": list(catalogue.GROUPS),
                "reports": rows,
                "stores": [{"key": o.key, "name_bn": o.name_bn, "name_en": o.name_en} for o in stores],
                "pools": dims(StockPool),
                "grades": dims(StockGrade),
            }
        )


class ReportRunView(APIView):
    """One catalogued report: `?fmt=json|pdf|xlsx|docx` plus the filters (`office`, `pool`, `grade`, `q`, `from`, `to`).
    Everything is scoped to the caller's offices; an unknown report or one they may not open is 404."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": VIEW}

    @extend_schema(responses={200: OpenApiTypes.OBJECT, (200, "application/pdf"): OpenApiTypes.BINARY})
    def get(self, request: Request, code: str) -> Any:
        from core.rbac.selectors import has_permission

        organization = current_organization(request)
        report = services_catalogue.report_for(code, lambda p: has_permission(request.user, organization, p))  # type: ignore[arg-type]
        params = services_catalogue.params_from(request.query_params)
        table = services_catalogue.run(request.user, organization, report, params)  # type: ignore[arg-type]
        fmt = request.query_params.get("fmt", "json")
        if fmt == "json":
            return Response(
                {
                    "code": report.code, "title_bn": table.title_bn, "title_en": table.title_en, "note_bn": table.note_bn,
                    "columns": [{"key": c.key, "bn": c.bn, "en": c.en, "kind": c.kind} for c in table.columns],
                    "rows": table.rows[:500], "count": len(table.rows), "totals": table.totals,
                }
            )  # fmt: skip
        if fmt not in export.MIME or fmt not in report.formats:
            raise ValidationFailed("Unknown format.", message_bn="অজানা ফরম্যাট।")
        header = services_catalogue.header_for(request.user, organization, report, params)  # type: ignore[arg-type]
        response = HttpResponse(export.render(table, header, fmt), content_type=export.MIME[fmt])
        response["Content-Disposition"] = f'attachment; filename="{report.code}.{fmt}"'
        return response
