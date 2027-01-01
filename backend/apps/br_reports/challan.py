# ruff: noqa: E501
"""br_reports: the Bangla government challan and gate pass. A BR paper is always in Bangla, digits too (rule 10).

`challan_for_issue`, `challan_for_req_issue`, `challan_for_transfer` and `challan_for_receipt` build one plain dict, so
the paper and the public page cannot disagree; `html` and `pdf` turn it into the paper as in docs/mockup/theme.html.
Printing (the random key of the QR code, original or copy) is in `services_papers.py`, the public page in
`public_page.py` (14.2)."""

from __future__ import annotations

import base64
import hashlib
import hmac
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from zoneinfo import ZoneInfo

import segno
from django.conf import settings
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from apps.br_items.selectors import unit_bn
from apps.br_org import holders
from apps.br_org.models import Employee, Office
from apps.br_store.models import BrIssueInfo, BrReceiptInfo, BrReqIssue, ReceiptStage
from apps.br_store.services_out import OFFICE_USE_BN, confirmed_by
from apps.br_transfer.models import TransferOrderInfo, TransferStage
from apps.inventory.models import InventoryTransaction
from apps.masterdata import selectors as masterdata_selectors
from core.common.exceptions import NotFoundError
from core.common.fonts import font_faces
from core.common.pdf import write_pdf
from core.files.selectors import open_file

from .numwords import bn_digits, quantity_text, quantity_words

Kind = Literal["challan", "gate_pass", "receipt"]
DHAKA = ZoneInfo("Asia/Dhaka")
_FONT = "font-family:ChallanBangla,ChallanLatin;font-size:9pt"
CSS = (
    "@page{size:A4;margin:16mm 14mm}"
    "body{font-family:ChallanBangla,ChallanLatin;font-size:11pt;color:#000;margin:0}"
    ".top{text-align:center;line-height:1.6}.top u{text-underline-offset:1mm}"
    ".facts{display:flex;justify-content:space-between;margin:5mm 0 2mm}"
    "h1{font-size:14pt;text-align:center;margin:4mm 0 3mm;text-decoration:underline;text-underline-offset:1mm}"
    "table{width:100%;border-collapse:collapse}tfoot td{padding:0;height:0;border-width:1px 0 0}th,td{border:1px solid #000;padding:1.6mm 2mm;vertical-align:top}"
    "th{text-align:center;vertical-align:middle}tr{break-inside:avoid}td.c{text-align:center}"
    ".signs{display:flex;justify-content:space-between;margin-top:10mm;break-inside:avoid;break-before:avoid}"
    ".sign{width:52mm;text-align:center}.sign i{display:block;height:14mm}.sign img{max-height:13mm;max-width:46mm}"
    ".sign div{border-top:1px solid #000;padding-top:1mm}.sign small{display:block;font-size:9pt}"
    ".qr{margin-top:6mm;font-size:9pt;break-inside:avoid}.qr img{height:24mm;width:24mm;display:block}"
    ".void{position:fixed;top:95mm;left:0;right:0;text-align:center;font-size:80pt;font-weight:700;color:#D9D9D9;"
    "transform:rotate(-30deg);z-index:-1}"
)
RECEIVER, CARRIER, SUPPLIER = "গ্রহণকারী", "প্রতিনিধির স্বাক্ষর", "সরবরাহকারী"  # the three places of BR's challan
CANCELLED_BN = "বাতিল"
TITLE = {"challan": "চালান", "gate_pass": "গেট পাস", "receipt": "মাল প্রাপ্তির রসিদ"}


# ---------------------------------------------------------------- the verification code
def verification_code(number: str) -> str:
    """`<number>.<12 hex>`: the number and a keyed hash of it. The B.R.E/1730 prints it, and challans did before 14.2:
    papers of that time still open."""
    mac = hmac.new(settings.SECRET_KEY.encode(), f"br-challan:{number}".encode(), hashlib.sha256).hexdigest()[:12]
    return f"{number}.{mac}"


def number_of(code: str) -> str:
    """The number inside such a code, or 404 when the hash does not match."""
    number, _, _mac = code.rpartition(".")
    if not number or not hmac.compare_digest(verification_code(number), code):
        raise NotFoundError("Challan not found.")
    return number


# ---------------------------------------------------------------- the data
def _stamp(value: datetime | None) -> date:
    return (value or datetime.now(tz=DHAKA)).astimezone(DHAKA).date()


def _person(employee: Employee | None) -> dict[str, str]:
    if employee is None:
        return {"name": "", "post": ""}
    return {"name": employee.name_bn, "post": employee.designation.name_bn}


def _signed(employee: Employee | None, acted: Any) -> dict[str, str]:
    """The person with their stored signature, but only when they did this step themselves. A name the system filled in
    (the office's In-Charge or operator) stays without one, to be signed by hand."""
    person = _person(employee)
    if employee is not None and acted is not None and employee.user_id == acted.pk and employee.signature is not None:
        with open_file(employee.signature) as picture:
            data = base64.b64encode(picture.read()).decode()
        person["sign"] = f"data:{employee.signature.content_type};base64,{data}"
    return person


def _staff(office: Office, code: str) -> Employee | None:
    return (
        Employee.objects.filter(office=office, designation__code=code, is_active=True)
        .select_related("designation")
        .order_by("employee_no")
        .first()
    )


def _employee_of(office: Office, user: Any) -> Employee | None:
    if user is None:
        return None
    return Employee.objects.filter(office=office, user=user, is_active=True).select_related("designation").first()


def _keeper(office: Office, issued_by: Any) -> Employee | None:
    """The Store Keeper who issued (D-BR-048 (11)); the office's first operator when that person is not one of its
    employees."""
    return _employee_of(office, issued_by) or _staff(office, "OPERATOR")


def _approval(document_id: Any) -> Any:
    """The first approval of this document: who and when."""
    from apps.workflow.models import ActionKind, ApprovalAction

    return (
        ApprovalAction.objects.filter(instance__document_id=document_id, action=ActionKind.APPROVE)
        .select_related("actor")
        .order_by("created_at")
        .first()
    )


def _acted_for(office: Office, user: Any, at: Any) -> dict[str, str] | None:
    """For whom the person stood in at the store at that moment."""
    if user is None or office.warehouse_id is None:
        return None
    return holders.note(office.organization, office.warehouse_id, user.pk, at)


def _incharge(office: Office, approver_user: Any) -> Employee | None:
    """The Store In-Charge who approved this document, else the office's In-Charge."""
    approver = _employee_of(office, approver_user)
    if approver is not None and approver.designation.code == "SSAE/WAY":
        return approver
    return _staff(office, "SSAE/WAY")


def _incharge_signed(office: Office, document_id: Any, confirmed: tuple[Any, Any] | None = None) -> dict[str, str]:
    """The In-Charge's place on the paper. Who acted for the In-Charge signs, and the paper shows both names.
    `confirmed`: who let a stock out go with their code, and when (13.3); else who approved it counts."""
    action = None if confirmed else _approval(document_id)
    user, at = confirmed or ((action.actor, action.created_at) if action else (None, None))
    stood_in = _acted_for(office, user, at)
    if stood_in is not None and stood_in["post"] == "SSAE":
        person = _signed(Employee.objects.filter(user=user).select_related("designation").first(), user)
        person["acting"] = f"ভারপ্রাপ্ত, {stood_in['name_bn']} এর পক্ষে" if stood_in["name_bn"] else "ভারপ্রাপ্ত"
        return person
    return _signed(_incharge(office, user), user)


def _reversed(transaction: InventoryTransaction | None) -> bool:
    return transaction is not None and InventoryTransaction.objects.filter(reverses=transaction).exists()


def _line(item: Any, uom: Any, qty: Decimal, pool: Any, grade: Any, ft_in: set[str]) -> dict[str, str]:
    is_ft = uom.code in ft_in
    return {
        "name": item.name_bn or item.name_en,
        "code": item.code,
        "pool": pool.name_bn or pool.code,
        "grade": grade.name_bn or grade.code,
        "qty": quantity_text(qty, is_ft),
        "words": quantity_words(qty, is_ft),
        "unit": "" if is_ft else unit_bn(uom),  # feet and inches name themselves
    }


def challan_for_issue(info: BrIssueInfo, kind: Kind = "challan") -> dict[str, Any]:
    """The paper of one issue (a stock-out against a requisition or a direct one)."""
    organization = info.organization
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    document = info.document
    lines = [
        _line(x.item, x.uom, x.qty, x.pool, x.grade, ft_in)
        for x in document.lines.select_related("item", "uom", "pool", "grade").order_by("line_no")
    ]
    if info.employee is not None:
        to = f"{info.employee.name_bn}, {info.employee.designation.name_bn}"
        receiver = _person(info.employee)
    elif info.gang is not None:
        to = f"গ্যাং নং {bn_digits(info.gang.number)}"
        receiver = {"name": to, "post": ""}
    else:  # the same words as in the memo register
        to = OFFICE_USE_BN
        receiver = {"name": "", "post": ""}
    transaction = getattr(document, "transaction", None)
    return {
        "kind": kind,
        "paper": ("direct_out", info.document_id),
        "cancelled": _reversed(transaction),
        "number": info.challan_no,
        "date": _stamp(getattr(transaction, "created_at", None) or info.created_at),
        "office": info.office,
        "to": to,
        "lines": lines,
        "remarks": info.work_desc_bn or info.work_type.name_bn,
        "signers": [
            (RECEIVER, receiver),
            (CARRIER, _person(None)),
            (SUPPLIER, _incharge_signed(info.office, info.document_id, confirmed_by(info))),
        ],
    }


def challan_for_req_issue(made: Any, kind: Kind = "challan") -> dict[str, Any]:
    """The paper of one handing out against a requisition: what left the store in that posting, to whom, for which work."""
    from django.db.models import Sum

    from apps.inventory.models import InventoryMovement

    requisition = made.requisition
    info = requisition.br_req
    ft_in = set(masterdata_selectors.ft_in_unit_codes(made.organization))
    moves = (
        InventoryMovement.objects.filter(txn=made.issue.transaction, qty_delta__lt=0)
        .values("item_id", "pool_id", "grade_id")
        .annotate(q=Sum("qty_delta"))
        .order_by("item__code")
    )
    from apps.inventory.models import StockGrade, StockPool
    from apps.masterdata.models import Item

    items = {i.pk: i for i in Item.objects.filter(pk__in={m["item_id"] for m in moves}).select_related("base_uom")}
    pools = {p.pk: p for p in StockPool.objects.filter(pk__in={m["pool_id"] for m in moves})}
    grades = {g.pk: g for g in StockGrade.objects.filter(pk__in={m["grade_id"] for m in moves})}
    lines = [
        _line(
            items[m["item_id"]],
            items[m["item_id"]].base_uom,
            -m["q"],
            pools[m["pool_id"]],
            grades[m["grade_id"]],
            ft_in,
        )
        for m in moves
    ]
    who = info.requester_employee
    if who is not None:
        to, receiver = f"{who.name_bn}, {who.designation.name_bn}", _person(who)
    elif info.gang is not None:
        to = f"গ্যাং নং {bn_digits(info.gang.number)}"
        receiver = {"name": to, "post": ""}
    else:
        to, receiver = "", {"name": "", "post": ""}
    confirmed = (made.confirmed_by, made.confirmed_at) if made.confirmed_by_id else None
    return {
        "kind": kind,
        "paper": ("requisition_issue", made.pk),
        "cancelled": _reversed(made.issue.transaction),
        "number": made.challan_no,
        "date": _stamp(made.created_at),
        "office": info.office,
        "to": to,
        "lines": lines,
        "remarks": info.work_type.name_bn if info.work_type else "",
        "signers": [
            (RECEIVER, receiver),
            (CARRIER, _person(None)),
            (SUPPLIER, _incharge_signed(info.office, info.requisition_id, confirmed)),
        ],
    }


def challan_for_transfer(info: TransferOrderInfo, kind: Kind = "challan") -> dict[str, Any]:
    """The paper of one transfer between two stores: the challan and the gate pass of the dispatch."""
    ft_in = set(masterdata_selectors.ft_in_unit_codes(info.organization))
    number = info.challan_no if kind == "challan" else info.gate_pass_no
    confirmed = (info.confirmed_by, info.confirmed_at) if info.confirmed_by_id else None
    return {
        "kind": kind,
        "paper": ("transfer", info.pk),
        "cancelled": info.stage == TransferStage.CANCELLED,
        "number": number,
        "challan_no": info.challan_no,
        "date": _stamp(info.dispatched_at or info.created_at),
        "office": info.source,
        "to": info.destination.name_bn,
        "lines": [
            _line(x.item, x.item.base_uom, x.qty, x.pool, x.grade, ft_in)
            for x in info.lines.select_related("item__base_uom", "pool", "grade").order_by("line_no")
        ],
        # who ordered it stands in the remarks, as on the challans of BR
        "remarks": " ".join(
            x for x in (info.order_text_bn, f"আদেশদাতা: {info.officers_bn}।" if info.officers_bn else "") if x
        ),
        "signers": [
            (RECEIVER, _person(_staff(info.destination, "OPERATOR"))),
            (CARRIER, _person(info.carrier)),
            (
                SUPPLIER,
                (
                    _incharge_signed(info.source, info.pk, confirmed)
                    if confirmed
                    else _person(_staff(info.source, "SSAE/WAY"))
                ),
            ),
        ],
    }


def challan_for_receipt(info: BrReceiptInfo) -> dict[str, Any]:
    """The receipt of one posted stock in. Layout proposed by us (no BR form on file); BR may correct it (D-BR-056)."""
    ft_in = set(masterdata_selectors.ft_in_unit_codes(info.organization))
    document = info.document
    lines = [
        _line(x.item, x.uom, x.qty, x.pool, x.grade, ft_in)
        for x in document.lines.select_related("item", "uom", "pool", "grade").order_by("line_no")
    ]
    papers = " · ".join(
        x
        for x in (
            f"ভাউচার/চালান: {info.voucher_no}" if info.voucher_no else "",
            f"ক্রয় চাহিদা: {info.pr_ref}" if info.pr_ref else "",
        )
        if x
    )
    return {
        "kind": "receipt",
        "paper": ("receipt", document.pk),
        "cancelled": info.stage == ReceiptStage.REVERSED,
        "number": document.number,
        "date": info.received_on,
        "office": info.office,
        "to": info.from_whom,
        "lines": lines,
        "remarks": papers,
        "signers": [
            ("স্টোর কিপার", _signed(_keeper(info.office, info.created_by), info.created_by)),
            ("স্টোর ইনচার্জ", _incharge_signed(info.office, info.document_id)),
        ],
    }


# ---------------------------------------------------------------- the paper
def qr_data_uri(url: str) -> str:
    svg = segno.make(url, error="m").svg_inline(scale=4, border=1)
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def _margin(place: str, text: str) -> str:
    """A line in the margin of every page. `text` is ours: no quotes in it."""
    return f"@page{{@{place}{{content:'{text}';{_FONT}}}}}"


def _page_marks(data: dict[str, Any], copy_at: datetime | None) -> str:
    """The number on the pages that follow; "copy" with the time, and "cancelled", on every page."""
    number = "".join(c for c in str(data["number"]) if c.isalnum() or c in " ./-")
    pages = "content:'পৃষ্ঠা ' counter(page,bengali) '/' counter(pages,bengali)"
    marks = [f"@page{{@bottom-right{{{pages};{_FONT}}}}}"]
    marks.append(_margin("top-left", f"{TITLE[data['kind']]} নং- {bn_digits(number)}"))
    marks.append("@page:first{@top-left{content:none}}")
    if copy_at is not None:
        at = bn_digits(copy_at.astimezone(DHAKA).strftime("%d/%m/%Y %H:%M"))
        marks.append(_margin("top-right", f"অনুলিপি, ছাপা {at}"))
    if data["cancelled"]:
        marks.append(_margin("top-center", CANCELLED_BN))
    return "".join(marks)


def html(data: dict[str, Any], verify_url: str = "", copy_at: datetime | None = None) -> str:
    """The paper as in theme.html (`challan`). Without `verify_url` it has no QR code; `copy_at` marks a copy."""
    kind: Kind = data["kind"]
    office: Office = data["office"]
    # The remarks are the last column, one cell joined over every row.
    rows = format_html_join(
        "",
        "<tr><td class=c>{}</td><td>{}</td><td class=c>{}</td><td>{} ({}) {}</td>{}</tr>",
        (
            (
                bn_digits(f"{n:02d}"), x["name"], x["grade"], x["qty"], x["words"], x["unit"],
                format_html("<td rowspan={}>{}</td>", len(data["lines"]), data["remarks"]) if n == 1 else "",
            )
            for n, x in enumerate(data["lines"], start=1)
        ),
    )  # fmt: skip
    signs = format_html_join(
        "",
        "<div class=sign><i>{}</i><div>{}<small>{}</small><small>{}</small>{}</div></div>",
        (
            (
                format_html('<img src="{}">', p["sign"]) if p.get("sign") else "",
                role,
                p["name"],
                p["post"],
                format_html("<small>({})</small>", p["acting"]) if p.get("acting") else "",
            )
            for role, p in data["signers"]
        ),
    )
    style = font_faces("ChallanLatin", "ChallanBangla") + CSS + _page_marks(data, copy_at)
    ref = data.get("challan_no") if kind == "gate_pass" else ""
    return str(
        format_html(
            "<!doctype html><html lang=bn><head><meta charset=utf-8><title>{} {}</title><style>{}</style></head><body>"
            "{}<div class=top>গণপ্রজাতন্ত্রী বাংলাদেশ সরকার<br>উর্ধ্বতন উপ-সহকারী প্রকৌশলী/পথ এর কার্যালয়<br>"
            "<u>বাংলাদেশ রেলওয়ে, {}।</u></div>"
            "<div class=facts><span>নং- {}</span><span>তারিখঃ {} ইং</span></div><div>{}ঃ {}</div>{}<h1>{}</h1>"
            "<table><thead><tr><th style='width:9%'>ক্রমিক</th><th>মালের বিবরণ</th><th style='width:12%'>ধরণ</th>"
            "<th style='width:25%'>পরিমাণ</th><th style='width:25%'>মন্তব্য</th></tr></thead>"
            "<tbody>{}</tbody><tfoot><tr><td colspan=5></td></tr></tfoot></table><div class=signs>{}</div>{}</body></html>",
            TITLE[kind],
            data["number"],
            mark_safe(style),  # noqa: S308  (our own style sheet)
            format_html("<div class=void>{}</div>", CANCELLED_BN) if data["cancelled"] else "",
            office.place_bn,
            bn_digits(data["number"]),
            bn_digits(data["date"].strftime("%d.%m.%Y")),
            "প্রেরক" if kind == "receipt" else "প্রাপক",
            data["to"],
            format_html("<div>চালান নং- {}</div>", bn_digits(ref)) if ref and ref != data["number"] else "",
            TITLE[kind],
            rows,
            signs,
            (
                format_html(
                    '<div class=qr><img src="{}">কাগজটি আসল কি না, কোডটি স্ক্যান করে দেখুন।</div>',
                    qr_data_uri(verify_url),
                )
                if verify_url
                else ""
            ),
        )
    )


def pdf(data: dict[str, Any], verify_url: str = "", copy_at: datetime | None = None) -> bytes:
    from weasyprint import HTML  # loads Pango: only when a PDF is asked for

    return write_pdf(HTML(string=html(data, verify_url, copy_at)))


def lookup(number: str) -> dict[str, Any]:
    """For a code printed before 14.2: the challan with this number (an issue or a transfer), or 404. A number given
    twice is not shown (it cannot be told apart)."""
    issues = list(BrIssueInfo.objects.filter(challan_no=number).select_related("organization")[:2])
    transfers = list(TransferOrderInfo.objects.filter(challan_no=number).select_related("organization")[:2])
    if not issues and not transfers:  # the QR of a gate pass carries the gate pass number
        passes = list(TransferOrderInfo.objects.filter(gate_pass_no=number).select_related("organization")[:2])
        if len(passes) == 1:
            return challan_for_transfer(passes[0], "gate_pass")
    if not issues and not transfers:  # a handing out against a requisition
        made = list(
            BrReqIssue.objects.filter(challan_no=number).select_related(
                "organization", "issue__transaction", "requisition__br_req__office", "requisition__br_req__work_type"
            )[:2]
        )
        if len(made) == 1:
            return challan_for_req_issue(made[0])
    if len(issues) + len(transfers) != 1:
        raise NotFoundError("Challan not found.")
    return challan_for_issue(issues[0]) if issues else challan_for_transfer(transfers[0])
