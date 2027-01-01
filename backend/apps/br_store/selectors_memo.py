"""br_store: read queries of the memo numbers and their register (14.1). The scope of the register comes from
`br_org.selectors.office_qs`."""

from __future__ import annotations

import io
import uuid
from collections import defaultdict
from collections.abc import Iterable
from datetime import date
from typing import Any

from django.db.models import Exists, OuterRef, Q, QuerySet
from openpyxl import Workbook

from apps.br_org import selectors as org_selectors
from apps.br_org.models import Office
from core.accounts.models import User
from core.common.digits import bangla_digits
from core.common.exceptions import ValidationFailed
from core.organizations.models import Organization

from .models import MemoAssignment, MemoEntry, MemoFile, MemoKind, MemoState

VIEW = "br.reports.view"
MAX_EXCEL = 50_000
KIND_BN = {
    MemoKind.CHALLAN: "চালান", MemoKind.GATE_PASS: "গেট পাস", MemoKind.TRANSFER_ORDER: "স্থানান্তর আদেশ",
    MemoKind.MONTHLY_RETURN: "মাসিক রিটার্ন",
}  # fmt: skip
STATE_BN = {MemoState.GIVEN: "দেওয়া হয়েছে", MemoState.CANCELLED: "বাতিল"}
# Why a number was cancelled. The register keeps it in Bangla, followed by the words of the person who asked.
REVERSED, REOPENED, ORDER_CANCELLED = "রিভার্স", "মাস পুনরায় খোলা হয়েছে", "আদেশ বাতিল"
CAUSE_EN = {REVERSED: "Reversed", REOPENED: "Month re-opened", ORDER_CANCELLED: "Order cancelled"}


def in_force(office: Office, kind: str, day: date) -> MemoFile | None:
    """The file number for papers of this kind on that day: the kind's own, else the main one."""
    rows = (
        MemoAssignment.objects.filter(office=office, valid_from__lte=day, kind__in={kind, MemoKind.MAIN})
        .select_related("file")
        .order_by("-valid_from")
    )
    found: dict[str, MemoFile] = {}
    for row in rows:
        found.setdefault(row.kind, row.file)
    return found.get(kind) or found.get(MemoKind.MAIN)


# ---------------------------------------------------------------- the settings page
def _numbers(rows: Iterable[MemoAssignment], day: date) -> list[dict[str, Any]]:
    """The numbers of one store, the newest first, with their state on `day`."""
    from .services_memo import FORMATS

    current: set[str] = set()
    out = []
    for row in rows:
        if row.valid_from > day:
            state = "COMING"
        else:
            state = "PAST" if row.kind in current else "IN_FORCE"
            current.add(row.kind)
        names = [name for name, _ in FORMATS[row.file.digits]]
        out.append({
            "id": str(row.pk), "kind": row.kind, "digits": row.file.digits, "text": row.file.text,
            "parts": dict(zip(names, row.file.text.split("."), strict=True)), "valid_from": row.valid_from,
            "state": state, "reason": row.reason,
            "removable": row.valid_from > day or not row.used,  # type: ignore[attr-defined]
        })  # fmt: skip
    return out


def overview(organization: Organization, offices: QuerySet[Office]) -> dict[str, Any]:
    """The two formats and, per store, every number it has or had."""
    from .services_memo import FORMATS, today

    day = today()
    of_store: dict[uuid.UUID, list[MemoAssignment]] = defaultdict(list)
    for row in (
        MemoAssignment.objects.filter(organization=organization, office__in=offices)
        .select_related("file")
        .annotate(used=Exists(MemoEntry.objects.filter(file=OuterRef("file"))))
        .order_by("kind", "-valid_from")
    ):
        of_store[row.office_id].append(row)
    stores = offices.filter(level__is_store=True, warehouse__isnull=False).order_by("key")
    return {
        "formats": {str(d): [{"name": n, "length": size} for n, size in parts] for d, parts in FORMATS.items()},
        "kinds": MemoKind.values,
        "today": day,
        "stores": [
            {"key": o.key, "name_bn": o.name_bn, "name_en": o.name_en, "numbers": _numbers(of_store[o.pk], day)}
            for o in stores
        ],
    }


# ---------------------------------------------------------------- the register
def register(user: User, organization: Organization, params: Any) -> QuerySet[MemoEntry]:
    """The register of the stores the person sees. Filters: office, kind, state, year, q (number or receiver)."""
    rows = MemoEntry.objects.filter(
        organization=organization, office__in=org_selectors.office_qs(user, organization, VIEW)
    ).select_related("office")
    if office := params.get("office"):
        rows = rows.filter(office__key=office)
    if (kind := params.get("kind")) in KIND_BN:
        rows = rows.filter(kind=kind)
    if (state := params.get("state")) in STATE_BN:
        rows = rows.filter(state=state)
    if year := params.get("year"):
        try:
            rows = rows.filter(year=int(year))
        except ValueError:
            raise ValidationFailed("`year` must be a number.", message_bn="`year` একটি সংখ্যা হবে।") from None
    if q := str(params.get("q") or "").strip()[:100]:
        latin = q.translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789"))
        rows = rows.filter(Q(number__icontains=latin) | Q(receiver_bn__icontains=q) | Q(receiver_en__icontains=q))
    return rows.order_by("-given_on", "-created_at", "-seq")


def _link(row: MemoEntry) -> str:
    """The address of the paper itself; empty when the order has no print of its own."""
    if row.paper_type in ("direct_out", "requisition_issue"):
        return f"/api/v1/br/docs/issue/{row.paper_id}/challan.pdf"
    if row.paper_type == "monthly_return":
        # a re-opened month is not what this number stood on any more
        return f"/api/v1/br/monthly-returns/{row.paper_id}/file/" if row.state == MemoState.GIVEN else ""
    kind = {MemoKind.CHALLAN: "challan", MemoKind.GATE_PASS: "gate-pass"}.get(MemoKind(row.kind))
    return f"/api/v1/br/docs/transfer/{row.paper_id}/{kind}.pdf" if kind else ""


def cancel_reason_en(row: MemoEntry) -> str:
    """The reason for an English page: our own word is translated, what a person wrote stays as written."""
    cause, colon, words = row.cancel_reason.partition(":")
    return CAUSE_EN.get(cause, cause) + colon + words


def register_row(row: MemoEntry) -> dict[str, Any]:
    return {
        "id": str(row.pk), "number": row.number, "year": row.year, "seq": row.seq, "kind": row.kind,
        "date": row.given_on, "office": row.office.key, "office_name_bn": row.office.name_bn,
        "office_name_en": row.office.name_en, "receiver_bn": row.receiver_bn, "receiver_en": row.receiver_en,
        "state": row.state, "cancel_reason": row.cancel_reason,
        "cancel_reason_en": cancel_reason_en(row), "paper_type": row.paper_type,
        "paper_id": str(row.paper_id), "link": _link(row),
    }  # fmt: skip


def register_xlsx(rows: QuerySet[MemoEntry]) -> bytes:
    """The register as BR keeps it: Bangla, the digits too."""
    if rows.count() > MAX_EXCEL:
        raise ValidationFailed(
            "Too many rows for one file. Choose a year or a store.",
            message_bn="এক ফাইলে অনেক বেশি সারি। একটি বছর বা স্টোর বেছে নিন।",
        )
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.title = "স্মারক রেজিস্টার"
    sheet.append(["স্মারক নম্বর", "কাগজ", "তারিখ", "স্টোর", "প্রাপক", "অবস্থা", "বাতিলের কারণ"])
    for row in rows:
        cells = [
            bangla_digits(row.number), KIND_BN[MemoKind(row.kind)], bangla_digits(f"{row.given_on:%d/%m/%Y}"),
            row.office.name_bn, row.receiver_bn, STATE_BN[MemoState(row.state)], row.cancel_reason,
        ]  # fmt: skip
        sheet.append(cells)
        for cell in sheet[sheet.max_row]:
            cell.data_type = "s"  # a name that begins with = is text, never a formula
    for column, width in zip("ABCDEFG", (36, 18, 14, 26, 34, 14, 40), strict=True):
        sheet.column_dimensions[column].width = width
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
