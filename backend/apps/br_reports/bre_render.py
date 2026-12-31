# ruff: noqa: E501
"""br_reports: the B.R.E/1730 on paper (PDF, A4 landscape) and in Excel (6.2). Always Bangla, digits too (rule 10)."""

from __future__ import annotations

import io
from datetime import date
from decimal import Decimal
from typing import Any

from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter

from core.common.exceptions import NotFoundError
from core.common.fonts import font_faces

from . import labels
from .bre1730 import Entry, Return, Row, Section
from .challan import verification_code
from .export import as_text, safe_row
from .numwords import bn_digits, quantity_text

CSS = (
    "@page{size:A4 landscape;margin:10mm 8mm 14mm;@bottom-right{content:'পৃষ্ঠা ' counter(page, bengali) ' / ' counter(pages, bengali);font-size:8pt}}"
    "body{font-family:BreBangla,BreLatin;font-size:8pt;color:#000}"
    ".sec{break-before:page}.sec:first-of-type{break-before:auto}h1{font-size:12pt;text-align:center;margin:0}"
    "h2{font-size:10pt;text-align:center;margin:1mm 0 2mm}.head{width:100%;margin-bottom:2mm}.head td{padding:0}"
    ".head td:last-child{text-align:right}table.r{width:100%;border-collapse:collapse}"
    ".r th,.r td{border:1px solid #000;padding:1mm;vertical-align:top}.r thead{display:table-header-group}"
    ".r td.n{text-align:right;white-space:nowrap}.r tr{break-inside:avoid}.signs{display:flex;justify-content:space-between;margin-top:8mm}"
    ".signs div{border-top:1px solid #000;padding-top:1mm;min-width:50mm;text-align:center}.code{font-size:7pt;margin-top:2mm}"
)
HEAD = (
    "ক্রম",
    "মালামালের বিবরণ",
    "ক্যাটাগরি",
    "অনুমোদিত মজুদ",
    "প্রারম্ভিক",
    "প্রাপ্তি (সূত্র / কার কাছ থেকে / কোন কাজের জন্য / ভাউচার / পরিমাণ)",
    "মোট",
    "ইস্যু (সূত্র / কাকে / কোন কাজে / ভাউচার / পরিমাণ)",
    "সমাপনী",
    "মন্তব্য",
)


def division_code(office: Any) -> str:
    """The code of the division above a store (the "District" of the form), e.g. CTG."""
    node, seen = office, 0
    while node is not None and seen < 10:
        if node.level.code == "DIV":
            return str(node.display_code)
        node, seen = node.parent, seen + 1
    return ""


def _q(row: Row, qty: Decimal) -> str:
    return quantity_text(qty, row.ft_in)


def _entries(row: Row, entries: list[Entry]) -> str:
    if not entries:
        return ""
    return str(
        format_html_join(
            "",
            "<div>{} · {} · {} · {} · <b>{}</b></div>",
            ((e.ref, e.party or "—", e.work or "—", e.voucher or "—", _q(row, e.qty)) for e in entries),
        )
    )


def _section(ret: Return, section: Section, number: int, code: str) -> str:
    rows = format_html_join(
        "",
        "<tr><td class=n>{}</td><td>{} ({})</td><td>{}</td><td class=n>{}</td><td class=n>{}</td><td>{}</td><td class=n>{}</td><td>{}</td><td class=n>{}</td><td></td></tr>",
        (
            (
                bn_digits(n), r.item_name_bn, r.item_code, r.grade_name_bn,
                "" if r.sanction is None else _q(r, r.sanction), _q(r, r.opening), mark_safe(_entries(r, r.receipts)),  # noqa: S308
                _q(r, r.total), mark_safe(_entries(r, r.issues)), _q(r, r.closing),  # noqa: S308
            )
            for n, r in enumerate(section.rows, start=1)
        ),
    )  # fmt: skip
    first, last = ret.start, ret.end
    return str(
        format_html(
            "<section class=sec><table class=head><tr><td>জেলা: {}</td><td>B.R.E/1730</td></tr>"
            "<tr><td>শাখা: {} ({})</td><td>রিটার্ন {} থেকে {} পর্যন্ত</td></tr></table>"
            "<h2>{} (বিভাগ {})</h2><table class=r><thead><tr>{}</tr></thead><tbody>{}</tbody></table>"
            "<div class=signs><div>স্টোর কিপার<br>{}</div><div>স্টোর ইনচার্জ<br>{}</div><div>সহকারী প্রকৌশলী</div></div>"
            "<div class=code>যাচাই কোড: {}</div></section>",
            division_code(ret.office),
            ret.office.name_bn,
            ret.office.display_code,
            bn_digits(first.strftime("%d/%m/%Y")),
            bn_digits(last.strftime("%d/%m/%Y")),
            section.pool_name_bn,
            bn_digits(number),
            mark_safe("".join(f"<th>{h}</th>" for h in HEAD)),  # noqa: S308
            rows,
            ret.checked_by,
            ret.submitted_by,
            code,
        )
    )


def verification(ret: Return) -> str:
    return verification_code(f"BRE1730-{ret.office.key}-{ret.start:%Y%m}")


def html(ret: Return) -> str:
    code = verification(ret)
    body = "".join(_section(ret, s, n, code) for n, s in enumerate(ret.sections, start=1)) or (
        "<p>এই মাসে কোনো মজুদ বা লেনদেন নেই।</p>"
    )
    return str(
        format_html(
            "<!doctype html><html lang=bn><head><meta charset=utf-8><title>B.R.E/1730</title><style>{}</style></head><body>"
            "<h1>বাংলাদেশ রেলওয়ে — মাসিক রিটার্ন B.R.E/1730</h1>{}{}</body></html>",
            mark_safe(font_faces("BreLatin", "BreBangla") + CSS),  # noqa: S308
            format_html("<p>স্মারক নং: {}</p>", bn_digits(ret.memo_no)) if ret.memo_no else "",
            mark_safe(body),  # noqa: S308
        )
    )


def pdf(ret: Return) -> bytes:
    from weasyprint import HTML  # loads Pango: only when a PDF is asked for

    return bytes(HTML(string=html(ret)).write_pdf())


# ---------------------------------------------------------------- Excel
def xlsx(ret: Return) -> bytes:
    """One sheet per pool section, the same columns as the paper. A row with several entries takes several lines; the
    item columns are merged down."""
    book = Workbook()
    book.remove(book.active)
    thin = Side(style="thin")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    font = Font(name="Nirmala UI", size=10)
    bold = Font(name="Nirmala UI", size=10, bold=True)
    for number, section in enumerate(ret.sections or [Section("-", "—")], start=1):
        sheet = book.create_sheet(f"{number}-{section.pool_code}"[:31])
        sheet.append([f"বাংলাদেশ রেলওয়ে — B.R.E/1730 — {ret.office.name_bn} ({ret.office.display_code})"])
        sheet.append(
            [
                f"রিটার্ন {bn_digits(ret.start.strftime('%d/%m/%Y'))} থেকে {bn_digits(ret.end.strftime('%d/%m/%Y'))} · {section.pool_name_bn}"
                + (f" · স্মারক নং: {bn_digits(ret.memo_no)}" if ret.memo_no else "")
            ]
        )
        sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=18)
        sheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=18)
        sheet.cell(row=1, column=1).font = Font(name="Nirmala UI", size=12, bold=True)
        sheet.cell(row=2, column=1).font = font
        columns = ["ক্রম", "মালামালের বিবরণ", "ক্যাটাগরি", "অনুমোদিত মজুদ", "প্রারম্ভিক",
                   "প্রাপ্তি: সূত্র", "কার কাছ থেকে", "কোন কাজের জন্য", "ভাউচার", "পরিমাণ", "মোট",
                   "ইস্যু: সূত্র", "কাকে", "কোন কাজে", "ভাউচার", "পরিমাণ", "সমাপনী", "মন্তব্য"]  # fmt: skip
        sheet.append(columns)
        for c in range(1, len(columns) + 1):
            cell = sheet.cell(row=3, column=c)
            cell.font, cell.border = bold, box
            cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        line = 4
        for n, row in enumerate(section.rows, start=1):
            height = max(len(row.receipts), len(row.issues), 1)
            for i in range(height):
                r_, s_ = (row.receipts[i] if i < len(row.receipts) else None), (
                    row.issues[i] if i < len(row.issues) else None
                )
                sheet.append(safe_row([
                    bn_digits(n) if i == 0 else None, f"{row.item_name_bn} ({row.item_code})" if i == 0 else None,
                    row.grade_name_bn if i == 0 else None, ("" if row.sanction is None else _q(row, row.sanction)) if i == 0 else None,
                    _q(row, row.opening) if i == 0 else None,
                    r_.ref if r_ else None, r_.party if r_ else None, r_.work if r_ else None, r_.voucher if r_ else None,
                    _q(row, r_.qty) if r_ else None, _q(row, row.total) if i == 0 else None,
                    s_.ref if s_ else None, s_.party if s_ else None, s_.work if s_ else None, s_.voucher if s_ else None,
                    _q(row, s_.qty) if s_ else None, _q(row, row.closing) if i == 0 else None, None,
                ]))  # fmt: skip
            if height > 1:
                for col in (1, 2, 3, 4, 5, 11, 17, 18):
                    sheet.merge_cells(start_row=line, start_column=col, end_row=line + height - 1, end_column=col)
            for rr in range(line, line + height):
                for c in range(1, len(columns) + 1):
                    cell = sheet.cell(row=rr, column=c)
                    cell.font, cell.border = font, box
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
            line += height
        for c in range(1, len(columns) + 1):
            sheet.column_dimensions[get_column_letter(c)].width = 28 if c == 2 else 14
        sheet.freeze_panes = "A4"
    as_text(book)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def file_name(ret: Return, ext: str) -> str:
    day: date = ret.start
    return f"BRE1730-{ret.office.display_code}-{day:%Y-%m}.{ext}"


__all__ = ["file_name", "html", "pdf", "verification", "xlsx"]


def verify_page(number: str) -> str:
    """What anyone with the printed code of a B.R.E/1730 sees: the store, the month and the state of the return.
    `number` is `BRE1730-<office key>-<YYYYMM>`; an unknown return is 404."""
    from apps.br_org.models import Office

    from .models import MonthlyReturn

    key, _, stamp = number[len("BRE1730-") :].rpartition("-")
    offices = list(Office.objects.filter(key=key)[:2])
    if len(offices) != 1 or not stamp.isdigit() or len(stamp) != 6:
        raise NotFoundError("Return not found.")
    ret = MonthlyReturn.objects.filter(office=offices[0], year=int(stamp[:4]), month=int(stamp[4:])).first()
    if ret is None:
        raise NotFoundError("Return not found.")
    return str(
        format_html(
            "<!doctype html><html lang=bn><head><meta charset=utf-8><title>যাচাই</title></head><body>"
            "<h1>বাংলাদেশ রেলওয়ে</h1><h2>B.R.E/1730 যাচাই: সঠিক</h2><p>স্টোর: {}</p><p>মাস: {}</p>"
            "<p>অবস্থা: {}</p></body></html>",
            offices[0].name_bn,
            bn_digits(f"{ret.month:02d}/{ret.year}"),
            labels.bn(ret.status, ret.get_status_display()),
        )
    )
