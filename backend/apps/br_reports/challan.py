# ruff: noqa: E501
"""br_reports: the Bangla government challan and gate pass (6.1). A BR paper is always in Bangla, digits too (rule 10).

`challan_for_issue` / `challan_for_transfer` build one plain dict (so the paper and the verification page cannot
disagree); `html`, `pdf` and `verify_page` turn it into the paper. The verification code is the challan number plus a
keyed hash, so nothing new is stored and a guessed number does not open a page."""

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

from apps.br_org import holders
from apps.br_org.models import Employee, Office
from apps.br_store import selectors_memo
from apps.br_store.models import BrIssueInfo, BrReceiptInfo, BrReqIssue, MemoKind
from apps.br_store.services_out import confirmed_by
from apps.br_transfer.models import TransferOrderInfo
from apps.masterdata import selectors as masterdata_selectors
from core.common.exceptions import NotFoundError
from core.common.fonts import font_faces
from core.files.selectors import open_file

from .numwords import bn_digits, quantity_text, quantity_words

Kind = Literal["challan", "gate_pass", "receipt"]
DHAKA = ZoneInfo("Asia/Dhaka")
CSS = (
    "@page{size:A4;margin:14mm}body{font-family:ChallanBangla,ChallanLatin;font-size:11pt;color:#000}"
    ".top{text-align:center}.top img,.top .emblem{height:18mm;width:18mm;display:inline-block}"
    ".emblem{border:1px dashed #000;border-radius:50%}h1{font-size:15pt;margin:1mm 0}h2{font-size:12pt;margin:0}"
    "h3{font-size:14pt;text-align:center;margin:4mm 0;text-decoration:underline}"
    ".facts{width:100%}.facts td{padding:1mm 0}.facts td.r{text-align:right}"
    "table.lines{width:100%;border-collapse:collapse}.lines th,.lines td{border:1px solid #000;padding:2mm;vertical-align:top}"
    ".lines td.n{text-align:right}.lines td.remark{width:28%;font-size:10pt}.signs{display:flex;justify-content:space-between;margin-top:8mm}"
    ".sign{display:block}.sign i{display:block;height:14mm;text-align:center}.sign img{max-height:13mm;max-width:46mm}"
    ".signs div{border-top:1px solid #000;padding-top:1mm;min-width:48mm;text-align:center}"
    ".qr{margin-top:6mm}.qr img{height:24mm;width:24mm}.qr small{display:block;font-size:8pt}"
)
TITLE = {"challan": "চালান", "gate_pass": "গেট পাস", "receipt": "মাল প্রাপ্তির রসিদ"}


# ---------------------------------------------------------------- the verification code
def verification_code(number: str, year: int = 0) -> str:
    """`<number>.<12 hex>`: the number and a keyed hash of it. Opaque to a guesser, nothing is stored. A memo number
    comes back every year, so its year goes with it: `<number>~<year>.<12 hex>`."""
    number = f"{number}~{year}" if year else number
    mac = hmac.new(settings.SECRET_KEY.encode(), f"br-challan:{number}".encode(), hashlib.sha256).hexdigest()[:12]
    return f"{number}.{mac}"


def number_of(code: str) -> str:
    """The challan number inside a code (`<number>~<year>` for a memo number), or 404 when the hash does not match."""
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


def _line(item: Any, uom: Any, qty: Decimal, pool: Any, grade: Any, ft_in: set[str]) -> dict[str, str]:
    is_ft = uom.code in ft_in
    return {
        "name": item.name_bn or item.name_en,
        "code": item.code,
        "pool": pool.name_bn or pool.code,
        "grade": grade.name_bn or grade.code,
        "qty": quantity_text(qty, is_ft) + ("" if is_ft else f" {uom.name_bn or uom.code}"),
        "words": quantity_words(qty, is_ft),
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
    else:
        party = document.counterparty
        to = (party.name_bn or party.name_en) if party else ""
        receiver = {"name": to, "post": ""}
    transaction = getattr(document, "transaction", None)
    return {
        "kind": kind,
        "number": info.challan_no,
        "year": info.challan_year,
        "date": _stamp(getattr(transaction, "created_at", None) or info.created_at),
        "office": info.office,
        "to": to,
        "to_public": "",  # the public page never shows a person's name
        "lines": lines,
        "remarks": info.work_desc_bn or info.work_type.name_bn,
        "signers": [
            ("গ্রহণকারী", receiver),
            ("স্টোর কিপার", _signed(_keeper(info.office, info.created_by), info.created_by)),
            ("স্টোর ইনচার্জ", _incharge_signed(info.office, info.document_id, confirmed_by(info))),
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
        "number": made.challan_no,
        "year": made.challan_year,
        "date": _stamp(made.created_at),
        "office": info.office,
        "to": to,
        "to_public": "",
        "lines": lines,
        "remarks": info.work_type.name_bn if info.work_type else "",
        "signers": [
            ("গ্রহণকারী", receiver),
            ("স্টোর কিপার", _signed(_keeper(info.office, made.issue.issued_by), made.issue.issued_by)),
            ("স্টোর ইনচার্জ", _incharge_signed(info.office, info.requisition_id, confirmed)),
        ],
    }


def challan_for_transfer(info: TransferOrderInfo, kind: Kind = "challan") -> dict[str, Any]:
    """The paper of one transfer between two stores: the challan and the gate pass of the dispatch."""
    ft_in = set(masterdata_selectors.ft_in_unit_codes(info.organization))
    number = info.challan_no if kind == "challan" else info.gate_pass_no
    confirmed = (info.confirmed_by, info.confirmed_at) if info.confirmed_by_id else None
    return {
        "kind": kind,
        "number": number,
        "year": _memo_year("transfer", info.pk, kind, number),
        "challan_no": info.challan_no,
        "date": _stamp(info.dispatched_at or info.created_at),
        "office": info.source,
        "to": info.destination.name_bn,
        "to_public": info.destination.name_bn,  # an office, not a person
        "lines": [
            _line(x.item, x.item.base_uom, x.qty, x.pool, x.grade, ft_in)
            for x in info.lines.select_related("item__base_uom", "pool", "grade").order_by("line_no")
        ],
        # who ordered it stands in the remarks, as on the challans of BR
        "remarks": " ".join(
            x for x in (info.order_text_bn, f"আদেশদাতা: {info.officers_bn}।" if info.officers_bn else "") if x
        ),
        "carrier": _person(info.carrier),
        "signers": [
            ("গ্রহণকারী", _person(_staff(info.destination, "OPERATOR"))),
            ("বাহক", _person(info.carrier)),
            (
                "স্টোর ইনচার্জ",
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
        "number": document.number,
        "date": info.received_on,
        "office": info.office,
        "to": info.from_whom,
        "to_public": "",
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


def _emblem() -> str:
    from pathlib import Path

    for candidate in (Path(__file__).parent / "assets" / "gov-emblem.png",):
        if candidate.exists():
            return str(
                format_html('<img src="data:image/png;base64,{}">', base64.b64encode(candidate.read_bytes()).decode())
            )
    return '<div class="emblem"></div>'  # the neutral placeholder: never an imitation of the emblem


def html(data: dict[str, Any], verify_url: str) -> str:
    kind: Kind = data["kind"]
    office: Office = data["office"]
    count = len(data["lines"])
    # The remarks are the last column, one cell spanning every row, as on theme.html#challan (6.1).
    rows = format_html_join(
        "",
        "<tr><td class=n>{}</td><td>{} ({})<br>{}</td><td>{}</td><td class=n>{}</td><td>{}</td>{}</tr>",
        (
            (
                bn_digits(n), x["name"], x["code"], x["pool"], x["grade"], x["qty"], x["words"],
                format_html("<td class=remark rowspan={}>{}</td>", count, data["remarks"]) if n == 1 else "",
            )
            for n, x in enumerate(data["lines"], start=1)
        ),
    )  # fmt: skip
    signs = format_html_join(
        "",
        "<span class=sign><i>{}</i><div>{}<br>{}<br>{}{}</div></span>",
        (
            (
                format_html('<img src="{}">', p["sign"]) if p.get("sign") else "",
                role,
                p["name"],
                p["post"],
                format_html("<br>({})", p["acting"]) if p.get("acting") else "",
            )
            for role, p in data["signers"]
        ),
    )
    extra = f"চালান নং: {bn_digits(data['challan_no'])}" if kind == "gate_pass" and data.get("challan_no") else ""
    return str(
        format_html(
            "<!doctype html><html lang=bn><head><meta charset=utf-8><title>{}</title><style>{}</style></head><body>"
            "<div class=top>{}<h1>গণপ্রজাতন্ত্রী বাংলাদেশ সরকার</h1><h2>বাংলাদেশ রেলওয়ে</h2>"
            "<h2>উর্ধ্বতন উপ-সহকারী প্রকৌশলী/পথ এর কার্যালয়, বাংলাদেশ রেলওয়ে, {}</h2></div>"
            "<h3>{}</h3>"
            "<table class=facts><tr><td>নং: {}</td><td class=r>তারিখ: {}</td></tr><tr><td colspan=2>{}: {}</td></tr>"
            "<tr><td colspan=2>{}</td></tr></table>"
            "<table class=lines><thead><tr><th>ক্রম</th><th>বিবরণ</th><th>অবস্থা</th><th>পরিমাণ</th><th>কথায়</th><th>মন্তব্য</th></tr></thead>"
            "<tbody>{}</tbody></table><div class=signs>{}</div>"
            "{}</body></html>",
            f"{TITLE[kind]} {data['number']}",
            mark_safe(font_faces("ChallanLatin", "ChallanBangla") + CSS),  # noqa: S308  (our own style sheet)
            mark_safe(_emblem()),  # noqa: S308  (our own markup)
            office.name_bn,
            TITLE[kind],
            bn_digits(data["number"]),
            bn_digits(data["date"].strftime("%d/%m/%Y")),
            "প্রেরক" if kind == "receipt" else "প্রাপক",
            data["to"],
            extra,
            rows,
            signs,
            (
                ""
                if kind == "receipt"  # a receipt has no public verification page
                else format_html(
                    '<div class=qr><img src="{}"><small>যাচাই করুন: {}</small></div>',
                    qr_data_uri(verify_url),
                    verify_url,
                )
            ),
        )
    )


def pdf(data: dict[str, Any], verify_url: str) -> bytes:
    from weasyprint import HTML  # loads Pango: only when a PDF is asked for

    return bytes(HTML(string=html(data, verify_url)).write_pdf())


VERIFY_CSS = (
    "body{font-family:ChallanBangla,ChallanLatin;margin:0;background:#F4F7F5;color:#1C2430}"
    ".bar{background:#006A4E;color:#fff;padding:14px 20px;font-size:20px}"
    ".card{max-width:560px;margin:20px auto;background:#fff;border-radius:12px;padding:20px 24px;"
    "box-shadow:0 1px 4px rgba(0,0,0,.12)}"
    ".ok{color:#006A4E;font-size:22px;margin:0 0 12px}"
    "dl{display:grid;grid-template-columns:8em 1fr;gap:8px 12px;margin:0}dt{color:#5B6675}dd{margin:0}"
)


def verify_page(data: dict[str, Any]) -> str:
    """What anyone with the QR code sees: number, date, the two offices and the count of items. Nothing else.
    Themed like the app (the BR green bar and a card); still one plain HTML page that needs no script."""
    return str(
        format_html(
            "<!doctype html><html lang=bn><head><meta charset=utf-8>"
            "<meta name=viewport content='width=device-width,initial-scale=1'><title>যাচাই</title>"
            "<style>{}</style></head><body><div class=bar>বাংলাদেশ রেলওয়ে</div><div class=card>"
            "<h2 class=ok>{} যাচাই: সঠিক</h2><dl><dt>নং</dt><dd>{}</dd><dt>তারিখ</dt><dd>{}</dd>"
            "<dt>প্রেরক</dt><dd>{}</dd><dt>প্রাপক</dt><dd>{}</dd><dt>আইটেম সংখ্যা</dt><dd>{}</dd></dl>"
            "</div></body></html>",
            mark_safe(font_faces("ChallanLatin", "ChallanBangla") + VERIFY_CSS),  # noqa: S308
            TITLE[data["kind"]],
            bn_digits(data["number"]),
            bn_digits(data["date"].strftime("%d/%m/%Y")),
            data["office"].name_bn,
            data.get("to_public") or "—",
            bn_digits(len(data["lines"])),
        )
    )


def _memo_year(paper_type: str, paper_id: Any, kind: Kind, number: str) -> int:
    """The year of a paper's memo number; 0 for a paper numbered before 14.1."""
    given = selectors_memo.entry_of(paper_type, paper_id, kind.upper())
    return given.year if given is not None and given.number == number else 0


def _lookup_memo(number: str, year: int) -> dict[str, Any]:
    """The paper behind a line of the register."""
    given = selectors_memo.by_number(number, year)
    if given is not None and given.paper_type == "direct_out":
        return challan_for_issue(BrIssueInfo.objects.select_related("organization").get(document_id=given.paper_id))
    if given is not None and given.paper_type == "requisition_issue":
        return challan_for_req_issue(BrReqIssue.objects.select_related("organization").get(pk=given.paper_id))
    if given is not None and given.kind in (MemoKind.CHALLAN, MemoKind.GATE_PASS):
        order = TransferOrderInfo.objects.select_related("organization").get(pk=given.paper_id)
        return challan_for_transfer(order, "challan" if given.kind == MemoKind.CHALLAN else "gate_pass")
    raise NotFoundError("Challan not found.")


def lookup(number: str) -> dict[str, Any]:
    """The data of the challan with this number (an issue or a transfer), or 404. A number given in two organisations
    is not shown (it cannot be told apart)."""
    number, _, year = number.partition("~")
    if year:
        return _lookup_memo(number, int(year))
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
