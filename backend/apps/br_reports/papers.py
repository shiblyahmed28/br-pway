"""The printed papers (challan, gate pass) as data and as core print templates (UPSTREAM-006).

The two API routes of this app and core's `/documents/<kind>/<id>/print/<code>/` use the same functions, so the access
rule (a person sees the papers of the offices their scope reaches) is written once."""

from __future__ import annotations

import uuid
from typing import Any

from django.conf import settings
from django.db.models import Q

from apps.br_org import selectors as org_selectors
from apps.br_store.models import BrIssueInfo, BrReceiptInfo, BrReqIssue, ReceiptStage
from apps.br_transfer.models import TransferOrderInfo
from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.files import printing
from core.organizations.models import Organization

from . import challan

VIEW = "br.reports.view"


def verify_url(base: str, number: str, year: int = 0) -> str:
    return f"{base.rstrip('/')}/api/v1/br/verify/challan/{challan.verification_code(number, year)}/"


def issue_data(user: User, organization: Organization, pk: uuid.UUID) -> dict[str, Any]:
    offices = org_selectors.office_qs(user, organization, VIEW)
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
            return challan.challan_for_req_issue(made)
        raise NotFoundError("Issue not found.")
    return challan.challan_for_issue(info)


def transfer_data(user: User, organization: Organization, pk: uuid.UUID, kind: str) -> dict[str, Any]:
    """`kind` is "challan" or "gate-pass". Visible to the source and the destination store; any other office is 404."""
    if kind not in ("challan", "gate-pass"):
        raise NotFoundError("Unknown paper.")
    offices = org_selectors.office_qs(user, organization, VIEW)
    related = ("source", "destination", "carrier__designation", "confirmed_by")
    info = (
        TransferOrderInfo.objects.filter(organization=organization, pk=pk, source__in=offices)
        .select_related(*related)
        .first()
    ) or (
        TransferOrderInfo.objects.filter(organization=organization, pk=pk, destination__in=offices)
        .select_related(*related)
        .first()
    )
    if info is None:
        raise NotFoundError("Transfer not found.")
    return challan.challan_for_transfer(info, "gate_pass" if kind == "gate-pass" else "challan")


def receipt_data(user: User, organization: Organization, pk: uuid.UUID) -> dict[str, Any]:
    """The receipt of a posted stock in of an office the person's scope reaches; else 404 (D-BR-056)."""
    offices = org_selectors.office_qs(user, organization, VIEW)
    info = (
        BrReceiptInfo.objects.filter(
            organization=organization, office__in=offices, stage__in=(ReceiptStage.POSTED, ReceiptStage.REVERSED)
        )
        .filter(Q(pk=pk) | Q(document_id=pk))
        .select_related("office", "document", "created_by")
        .first()
    )
    if info is None:
        raise NotFoundError("Receipt not found.")
    return challan.challan_for_receipt(info)


def printed(data: dict[str, Any], base_url: str) -> printing.PrintedDocument:
    if not data["number"]:
        raise NotFoundError("This document has no number yet.")  # nothing is printed before the challan number is given
    name = f'{data["kind"]}-{data["number"].replace("/", "-")}.pdf'
    url = verify_url(base_url, data["number"], data.get("year", 0))
    return printing.PrintedDocument(challan.pdf(data, url), "application/pdf", name)


def _uuid(raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise NotFoundError() from None


def _issue_template(user: User, organization: Organization, pk: str) -> printing.PrintedDocument:
    return printed(issue_data(user, organization, _uuid(pk)), settings.BR_PUBLIC_URL)


def _receipt_template(user: User, organization: Organization, pk: str) -> printing.PrintedDocument:
    return printed(receipt_data(user, organization, _uuid(pk)), settings.BR_PUBLIC_URL)


def _transfer_template(kind: str) -> printing.Render:
    def render(user: User, organization: Organization, pk: str) -> printing.PrintedDocument:
        return printed(transfer_data(user, organization, _uuid(pk), kind), settings.BR_PUBLIC_URL)

    return render


def register() -> None:
    """Core's print route serves these (the web app keeps using this app's own routes)."""
    printing.register_print_template("issue", "challan", _issue_template)
    printing.register_print_template("stock_in", "receipt", _receipt_template)
    printing.register_print_template("transfer", "challan", _transfer_template("challan"))
    printing.register_print_template("transfer", "gate-pass", _transfer_template("gate-pass"))
