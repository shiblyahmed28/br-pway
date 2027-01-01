# ruff: noqa: E501
"""br_reports: the B.R.E/1730 on paper (PDF, A4 landscape) and in Excel (6.2). Always Bangla, digits too (rule 10)."""

from __future__ import annotations

import base64
import io
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

from django.utils.html import format_html, format_html_join
from django.utils.safestring import SafeString, mark_safe
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties

from core.common.exceptions import NotFoundError
from core.common.fonts import pdf_font_faces
from core.common.pdf import write_pdf

from . import labels
from .bre1730 import Entry, Return, Row, Section
from .challan import verification_code
from .export import as_text, safe_row
from .numwords import bn_digits, quantity_text

EMBLEM = Path(__file__).resolve().parent / "assets" / "br-logo.png"  # the official file, never drawn again
FORM = "কনজিউমেবল, পেটি ও স্টোরস: বিল্ডিং, পি-ওয়ে, সিগন্যাল, ব্রিজ"
NOTHING = "এই মাসে কোনো মজুদ বা লেনদেন নেই।"
GRADES = {"NEW": "নতুন", "SH": "S/H", "US": "U/S"}  # as BR writes them on the form
# The heading of the table, three lines: text, columns, rows.
HEAD: tuple[tuple[tuple[str, int, int], ...], ...] = (
    (
        ("ক্রমিক", 1, 3), ("মালের বিবরণ", 1, 3), ("ধরন", 1, 3), ("অনুমোদিত স্কেল", 1, 3), ("প্রারম্ভিক মজুদ", 1, 3),
        ("লেনদেন", 6, 1), ("সমাপনী মজুদ", 1, 3), ("মন্তব্য", 1, 3),
    ),
    (("মাসের প্রাপ্তি", 2, 1), ("মোট", 1, 2), ("মাসের প্রদান", 3, 1)),
    (("ভাউচার ও কোথা থেকে", 1, 1), ("পরিমাণ", 1, 1), ("চালান ও কাকে", 1, 1), ("কী কাজে", 1, 1), ("পরিমাণ", 1, 1)),
)  # fmt: skip
WIDTHS = (4, 15, 5, 6, 6, 17, 6, 6, 18, 10, 6, 6, 9)  # per cent; one for each of the 13 columns
MIDDLE, RIGHT = (0, 2, 3), (4, 6, 7, 10, 11)  # how the columns stand
_MARGIN = "font-family:BreBangla,BreLatin;font-size:8pt"
CSS = (
    "@page{size:A4 landscape;margin:12mm 8mm 14mm;"
    f"@top-left{{content:string(store);{_MARGIN}}}"
    f"@bottom-right{{content:string(pool) ', পৃষ্ঠা ' counter(page,bengali) '/' counter(pages,bengali);{_MARGIN}}}}}"
    "@page:first{margin-top:8mm;@top-left{content:none}}"
    "body{font-family:BreBangla,BreLatin;font-size:8pt;color:#000;margin:0}"
    ".top{display:flex;align-items:center;margin-bottom:3mm}.top img{height:20mm;width:15mm}"
    ".top .mid{flex:1;text-align:center}.top .side{width:62mm;text-align:right;font-weight:700}"
    ".form{font-size:12pt;font-weight:700}.when{font-size:10.5pt}.pool{font-size:10pt;font-weight:700;string-set:pool content()}"
    ".store{string-set:store content()}"
    "table{width:100%;border-collapse:collapse;table-layout:fixed}thead{display:table-header-group}"
    "th,td{border:.3mm solid #000;padding:.8mm 1mm;vertical-align:top;overflow-wrap:break-word}"
    "th{text-align:center;vertical-align:middle}td{border-top:0;border-bottom:0}.n td{border-top:.3mm solid #000}"
    ".c{text-align:center}.r{text-align:right}tr{break-inside:avoid}"
    # the line under the table, also where a page ends in the middle of an item
    "tfoot{display:table-footer-group}tfoot td{padding:0;height:0;border:0;border-top:.3mm solid #000}"
    ".end{break-before:avoid;break-inside:avoid}.signs{display:flex;justify-content:space-between;margin-top:18mm}"
    ".signs div{border-top:.3mm solid #000;padding-top:1mm;min-width:55mm;text-align:center}.code{font-size:7pt;margin-top:2mm}"
)


def division_code(office: Any) -> str:
    """The code of the division above a store (the "District" of the form), e.g. CTG."""
    node, seen = office, 0
    while node is not None and seen < 10:
        if node.level.code == "DIV":
            return str(node.display_code)
        node, seen = node.parent, seen + 1
    return ""


def _source(entry: Entry | None, *, work: bool) -> str:
    """The paper and the other side: "চালান ৫৪.০১…১২, হারুন মোল্লা". With `work` the reason stands in when nobody is
    named: a receipt has no column for it."""
    if entry is None:
        return ""
    paper = f"{entry.voucher_bn} {entry.voucher}" if entry.voucher else entry.ref
    return bn_digits(", ".join(x for x in (paper, entry.party or (entry.work if work else "")) if x))


def lines(row: Row, number: int) -> list[list[str]]:
    """One row of the form as printed, 13 cells a line: one line for each paper of the item. The PDF and the Excel both
    print these, so they cannot differ."""

    def qty(value: Decimal | None) -> str:
        return "" if value is None else quantity_text(value, row.ft_in)

    out = []
    for i in range(max(len(row.receipts), len(row.issues), 1)):
        came = row.receipts[i] if i < len(row.receipts) else None
        went = row.issues[i] if i < len(row.issues) else None
        first = i == 0
        remarks = dict.fromkeys(e.remark for e in (came, went) if e and e.remark)
        out.append([
            bn_digits(number) if first else "", row.item_name_bn if first else "",
            GRADES.get(row.grade, row.grade_name_bn) if first else "", qty(row.sanction) if first else "",
            qty(row.opening) if first else "", _source(came, work=True), qty(came.qty if came else None),
            qty(row.total) if first else "", _source(went, work=False), bn_digits(went.work) if went else "",
            qty(went.qty if went else None), qty(row.closing) if first else "", "; ".join(remarks),
        ])  # fmt: skip
    return out


def period(ret: Return) -> str:
    return bn_digits(f"রিটার্নের সময়কাল {ret.start:%d/%m/%Y} হতে {ret.end:%d/%m/%Y}")


def signatures(ret: Return) -> list[tuple[str, str]]:
    """Who signs and the name, empty while that step is open. The AEN/SAEN signs on paper."""
    above = ret.office.parent.place_bn if ret.office.parent else ""
    return [
        ("স্টোর কিপার", ret.checked_by),
        (ret.office.name_bn, ret.submitted_by),
        (f"AEN/SAEN {above}".strip(), ""),
    ]


def verification(ret: Return) -> str:
    return verification_code(f"BRE1730-{ret.office.key}-{ret.start:%Y%m}")


@lru_cache(maxsize=1)
def _emblem() -> str:
    return "data:image/png;base64," + base64.b64encode(EMBLEM.read_bytes()).decode()


def _table(section: Section) -> SafeString:
    head = format_html_join(
        "", "<tr>{}</tr>",
        ((format_html_join("", "<th colspan={} rowspan={}>{}</th>", ((c, r, text) for text, c, r in line)),) for line in HEAD),
    )  # fmt: skip
    kind = ["c" if n in MIDDLE else "r" if n in RIGHT else "l" for n in range(len(WIDTHS))]
    body = format_html_join(
        "",
        "<tr class={}>{}</tr>",
        (
            ("n" if i == 0 else "m", format_html_join("", "<td class={}>{}</td>", zip(kind, cells, strict=True)))
            for number, row in enumerate(section.rows, start=1)
            for i, cells in enumerate(lines(row, number))
        ),
    ) or format_html("<tr class=n><td class=c colspan=13>{}</td></tr>", NOTHING)
    return format_html(
        "<table><colgroup>{}</colgroup><thead>{}</thead><tbody>{}</tbody><tfoot><tr><td colspan=13></td></tr></tfoot></table>",
        format_html_join("", "<col style='width:{}%'>", ((w * 100 / sum(WIDTHS),) for w in WIDTHS)),
        head,
        body,
    )


def section_html(ret: Return, section: Section, last: bool) -> str:
    """One category as a document of its own, so its pages count from 1. The last one has the signatures."""
    memo = format_html("<div>স্মারক নং- {}</div>", bn_digits(ret.memo_no)) if ret.memo_no else ""
    end = format_html(
        "<div class=end><div class=signs>{}</div><div class=code>যাচাই কোড: {}</div></div>",
        format_html_join("", "<div>{}<br>{}</div>", signatures(ret)),
        verification(ret),
    )
    return str(
        format_html(
            "<!doctype html><html lang=bn><head><meta charset=utf-8><title>B.R.E/1730</title><style>{}</style></head><body>"
            "<div class=top><img src='{}' alt=''><div class=mid><div class=form>{}</div><div class=when>{}</div>"
            "<div class=pool>{}</div></div><div class=side>B.R.E/1730<br>জেলা: {}<br><span class=store>সেকশন: {}</span>{}</div></div>"
            "{}{}</body></html>",
            mark_safe(CSS),  # noqa: S308
            _emblem(),
            FORM,
            period(ret),
            section.pool_name_bn,
            division_code(ret.office),
            ret.office.name_bn,
            memo,
            _table(section),
            end if last else "",
        )
    )


def html(ret: Return, pool: str = "") -> list[str]:
    """The pages of each category, in the order of the form; with `pool` of that one only."""
    chosen = [s for s in ret.form if not pool or s.pool_code == pool]
    if not chosen:
        raise NotFoundError("Unknown category.")
    return [section_html(ret, s, last=s is chosen[-1]) for s in chosen]


def pdf(ret: Return, pool: str = "") -> bytes:
    from weasyprint import CSS as Sheet  # loads Pango: only when a PDF is asked for
    from weasyprint import HTML
    from weasyprint.text.fonts import FontConfiguration

    fonts = FontConfiguration()  # one for all five: loading the fonts takes time
    faces = Sheet(string=pdf_font_faces("BreLatin", "BreBangla"), font_config=fonts)
    parts = [HTML(string=page).render(font_config=fonts, stylesheets=[faces]) for page in html(ret, pool)]
    return write_pdf(parts[0].copy([page for part in parts for page in part.pages]))


# ---------------------------------------------------------------- Excel
FIRST_LINE = 8  # the rows of the items start here


def xlsx(ret: Return) -> bytes:
    """One sheet per category with the columns of the paper; an item with several papers takes several lines."""
    book = Workbook()
    book.remove(book.active)
    thin = Side(style="thin")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    font, bold = Font(name="Nirmala UI", size=10), Font(name="Nirmala UI", size=10, bold=True)
    wide = len(WIDTHS)
    for number, section in enumerate(ret.form, start=1):
        sheet = book.create_sheet(f"{number}-{section.pool_code}"[:31])
        memo = f" · স্মারক নং- {bn_digits(ret.memo_no)}" if ret.memo_no else ""
        for text in (
            FORM, period(ret), section.pool_name_bn,
            f"B.R.E/1730 · জেলা: {division_code(ret.office)} · সেকশন: {ret.office.name_bn}{memo}",
        ):  # fmt: skip
            sheet.append(safe_row([text]))
            sheet.merge_cells(start_row=sheet.max_row, start_column=1, end_row=sheet.max_row, end_column=wide)
            sheet.cell(row=sheet.max_row, column=1).font = bold
        taken: set[tuple[int, int]] = set()
        for r, line in enumerate(HEAD, start=FIRST_LINE - len(HEAD)):
            c = 1
            for text, columns, rows in line:
                while (r, c) in taken:
                    c += 1
                sheet.cell(row=r, column=c).value = text
                taken |= {(r + y, c + x) for y in range(rows) for x in range(columns)}
                if columns > 1 or rows > 1:
                    sheet.merge_cells(start_row=r, start_column=c, end_row=r + rows - 1, end_column=c + columns - 1)
            for c in range(1, wide + 1):
                cell = sheet.cell(row=r, column=c)
                cell.font, cell.border = bold, box
                cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        printed = [cells for n, row in enumerate(section.rows, start=1) for cells in lines(row, n)]
        last = FIRST_LINE + max(len(printed), 1) - 1
        for r, cells in enumerate(printed or [["", NOTHING] + [""] * (wide - 2)], start=FIRST_LINE):
            sheet.append(safe_row([x or None for x in cells]))
            for c in range(1, wide + 1):
                cell = sheet.cell(row=r, column=c)
                # as on the paper: a line above each item, none between the papers of one item
                above, below = thin if cells[0] or not printed else None, thin if r == last else None
                cell.font, cell.border = font, Border(left=thin, right=thin, top=above, bottom=below)
                side = "center" if c - 1 in MIDDLE else "right" if c - 1 in RIGHT else "left"
                cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal=side)
        for c, width in enumerate(WIDTHS, start=1):
            sheet.column_dimensions[get_column_letter(c)].width = width * 1.9
        sheet.freeze_panes = f"A{FIRST_LINE}"
        sheet.page_setup.orientation, sheet.page_setup.paperSize = "landscape", sheet.PAPERSIZE_A4
        sheet.page_setup.fitToHeight, sheet.sheet_properties.pageSetUpPr = 0, PageSetupProperties(fitToPage=True)
        sheet.print_title_rows = f"1:{FIRST_LINE - 1}"
    as_text(book)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def file_name(ret: Return, ext: str) -> str:
    day: date = ret.start
    return f"BRE1730-{ret.office.display_code}-{day:%Y-%m}.{ext}"


__all__ = ["file_name", "html", "lines", "pdf", "verification", "xlsx"]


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
