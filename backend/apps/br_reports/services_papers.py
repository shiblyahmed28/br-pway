"""br_reports: printing a challan, gate pass or receipt, and the public check of it (14.2; docs/WORKFLOW.md, "Challan").

The first print of a paper gives it a random key. The QR code holds that key: no id, no number. The original is the
first print by the Store Keeper or the In-Charge of the store that wrote the paper; every other print says that it is a
copy, and when it was printed."""

from __future__ import annotations

import secrets
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.br_org import holders
from apps.br_store.models import BrIssueInfo, BrReqIssue
from apps.br_transfer.models import TransferOrderInfo
from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.files import printing
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from . import challan
from .models import PaperPrint

POSTS = (holders.KEEPER, holders.IN_CHARGE)


def key_of(organization: Organization, data: dict[str, Any]) -> PaperPrint:
    """The row of this paper, locked; made on the first print."""
    paper_type, paper_id = data["paper"]
    row, _ = PaperPrint.objects.get_or_create(
        organization=organization, paper_type=paper_type, paper_id=paper_id, kind=data["kind"],
        defaults={"key": secrets.token_urlsafe(16)},
    )  # fmt: skip
    return PaperPrint.objects.select_for_update().get(pk=row.pk)


@transaction.atomic
def printed(user: User, organization: Organization, data: dict[str, Any], base_url: str) -> printing.PrintedDocument:
    """The paper as PDF. `data`: from `papers.py`, which checks that the person may see it."""
    if not data["number"]:
        raise NotFoundError("This document has no number yet.")  # nothing is printed before the number is given
    row, now = key_of(organization, data), timezone.now()
    of_the_store = user.pk in holders.holder_ids(data["office"], POSTS)
    original = of_the_store and row.original_at is None
    if original:
        row.original_at, row.original_by = now, user
    else:
        row.copies += 1
    row.save()
    url = ""
    if data["kind"] != "receipt" and settings_selectors.get("br.challan.qr", org=organization):
        url = f"{base_url.rstrip('/')}/api/v1/br/verify/challan/{row.key}/"
    content = challan.pdf(data, url, None if original else now)
    name = f'{data["kind"]}-{data["number"].replace("/", "-")}.pdf'
    return printing.PrintedDocument(content, "application/pdf", name)


# ---------------------------------------------------------------- the public check
def _paper(row: PaperPrint) -> dict[str, Any]:
    if row.paper_type == "direct_out":
        return challan.challan_for_issue(BrIssueInfo.objects.get(document_id=row.paper_id))
    if row.paper_type == "requisition_issue":
        return challan.challan_for_req_issue(BrReqIssue.objects.get(pk=row.paper_id))
    order = TransferOrderInfo.objects.get(pk=row.paper_id)
    return challan.challan_for_transfer(order, "gate_pass" if row.kind == "gate_pass" else "challan")


def public_facts(code: str) -> dict[str, Any]:
    """What anybody with the QR code may know, or 404. Codes with a dot are those of papers printed before 14.2."""
    if "." in code:
        data = challan.lookup(challan.number_of(code))
    else:
        row = PaperPrint.objects.filter(key=code).exclude(kind="receipt").first() if code else None
        if row is None:
            raise NotFoundError("Paper not found.")
        data = _paper(row)
    return {
        "kind": data["kind"], "number": data["number"], "date": data["date"], "store_bn": data["office"].name_bn,
        "store_en": data["office"].name_en, "lines": len(data["lines"]), "cancelled": data["cancelled"],
    }  # fmt: skip
