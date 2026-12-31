# ruff: noqa: E501
"""br_reports: the report catalogue's three file formats (6.4): PDF (A4 landscape, Bangla), Excel (raw numbers) and Word.
The Word file is written by hand as a minimal WordprocessingML package (D-BR-042): no new dependency."""

from __future__ import annotations

import io
import zipfile
from decimal import Decimal
from typing import Any
from xml.sax.saxutils import escape

from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from core.common.fonts import font_faces
from core.common.pdf import write_pdf

from .catalogue import Column, Table
from .numwords import bn_digits, money, quantity_text

MIME = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def cell_text(column: Column, row: dict[str, Any]) -> str:
    """One cell as printed: Bangla digits, feet-inches for ft-in quantities, money with two places."""
    value = row.get(column.key)
    if value is None or value == "":
        return ""
    if column.kind == "qty":
        return quantity_text(Decimal(value), bool(row.get("ft_in")))
    if column.kind == "money":
        return bn_digits(money(Decimal(value)))
    if column.kind == "int":
        return bn_digits(int(value))
    return bn_digits(str(value)) if column.kind == "date" else str(value)


def total_cells(table: Table) -> list[str]:
    cells = []
    for i, c in enumerate(table.columns):
        if c.key in table.totals:
            cells.append(
                cell_text(c, {c.key: table.totals[c.key]})
                if c.kind != "qty"
                else bn_digits(format(table.totals[c.key].normalize(), "f"))
            )
        else:
            cells.append("মোট" if i == 0 else "")
    return cells


# ---------------------------------------------------------------- Excel
def safe_row(values: list[Any]) -> list[Any]:
    """Text typed by store staff reaches the sheets: drop control characters (openpyxl refuses them)."""
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

    return [ILLEGAL_CHARACTERS_RE.sub("", v) if isinstance(v, str) else v for v in values]


def as_text(book: Any) -> None:
    """Keep every text cell text: openpyxl turns a string that starts with "=" into a live formula, and a voucher or a
    name typed as `=HYPERLINK(...)` must not run in the Excel of an officer."""
    for sheet in book.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value[:1] in ("=", "+", "-", "@") and cell.data_type == "f":
                    cell.data_type = "s"


def xlsx(table: Table, header: str) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = table.title_en[:31]
    font, bold = Font(name="Nirmala UI", size=10), Font(name="Nirmala UI", size=10, bold=True)
    sheet.append([f"বাংলাদেশ রেলওয়ে — {table.title_bn}" + (f" — {header}" if header else "")])
    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(len(table.columns), 1))
    sheet.cell(row=1, column=1).font = Font(name="Nirmala UI", size=12, bold=True)
    sheet.append([table.note_bn])
    sheet.append([c.bn for c in table.columns])
    for c in range(1, len(table.columns) + 1):
        sheet.cell(row=3, column=c).font = bold
        sheet.cell(row=3, column=c).alignment = Alignment(wrap_text=True, horizontal="center")
    for row in table.rows:
        sheet.append(
            safe_row(
                [
                    (
                        float(row[c.key])
                        if c.kind in ("qty", "money", "int") and row.get(c.key) is not None
                        else row.get(c.key, "")
                    )
                    for c in table.columns
                ]
            )
        )
        if row.get("subtotal"):
            for c in range(1, len(table.columns) + 1):
                sheet.cell(row=sheet.max_row, column=c).font = bold
    if table.totals:
        sheet.append(
            [
                float(table.totals[c.key]) if c.key in table.totals else ("মোট" if i == 0 else "")
                for i, c in enumerate(table.columns)
            ]
        )
        for c in range(1, len(table.columns) + 1):
            sheet.cell(row=sheet.max_row, column=c).font = bold
    for r in sheet.iter_rows(min_row=4):
        for cell in r:
            if cell.font != bold:
                cell.font = font
    for i in range(1, len(table.columns) + 1):
        sheet.column_dimensions[sheet.cell(row=3, column=i).column_letter].width = 24 if i <= 3 else 14
    sheet.freeze_panes = "A4"
    as_text(book)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


# ---------------------------------------------------------------- PDF
CSS = (
    "@page{size:A4 landscape;margin:10mm 8mm 14mm;@bottom-right{content:'পৃষ্ঠা ' counter(page, bengali) ' / ' counter(pages, bengali);font-size:8pt}}"
    "body{font-family:RepBangla,RepLatin;font-size:8pt;color:#000}h1{font-size:13pt;text-align:center;margin:0}"
    "h2{font-size:10pt;text-align:center;margin:1mm 0}p.n{text-align:center;margin:0 0 2mm}table{width:100%;border-collapse:collapse}"
    "th,td{border:1px solid #000;padding:1mm}thead{display:table-header-group}tr{break-inside:avoid}td.r{text-align:right;white-space:nowrap}"
    "tfoot td,tr.s td{font-weight:bold}"
)


def html(table: Table, header: str) -> str:
    right = {"qty", "money", "int"}
    head = format_html_join("", "<th>{}</th>", ((c.bn,) for c in table.columns))
    body = format_html_join(
        "",
        '<tr class="{}">{}</tr>',
        (
            (
                "s" if r.get("subtotal") else "",
                format_html_join(
                    "",
                    '<td class="{}">{}</td>',
                    (("r" if c.kind in right else "", cell_text(c, r)) for c in table.columns),
                ),
            )
            for r in table.rows
        ),
    )
    foot = (
        format_html(
            "<tfoot><tr>{}</tr></tfoot>", format_html_join("", "<td>{}</td>", ((x,) for x in total_cells(table)))
        )
        if table.totals
        else ""
    )
    empty = "" if table.rows else format_html("<p class=n>{}</p>", "কোনো তথ্য নেই।")
    return str(
        format_html(
            "<!doctype html><html lang=bn><head><meta charset=utf-8><title>{}</title><style>{}</style></head><body>"
            "<h1>বাংলাদেশ রেলওয়ে</h1><h2>{}</h2><p class=n>{} {}</p><table><thead><tr>{}</tr></thead><tbody>{}</tbody>{}</table>{}</body></html>",
            table.title_en,
            mark_safe(font_faces("RepLatin", "RepBangla") + CSS),  # noqa: S308
            table.title_bn,
            header,
            table.note_bn,
            head,
            body,
            foot,
            empty,
        )
    )


def pdf(table: Table, header: str) -> bytes:
    from weasyprint import HTML

    return write_pdf(HTML(string=html(table, header)))


# ---------------------------------------------------------------- Word
_NS = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)


def _field(code: str) -> str:
    return (
        f'<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> {code} </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
    )


FOOTER = (
    f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {_NS}><w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
    f'<w:r><w:t xml:space="preserve">পৃষ্ঠা </w:t></w:r>{_field("PAGE")}<w:r><w:t xml:space="preserve"> / </w:t></w:r>{_field("NUMPAGES")}'
    "</w:p></w:ftr>"
)


def _p(text: str, bold: bool = False, size: int = 18, center: bool = False) -> str:
    props = (
        ("<w:b/>" if bold else "")
        + f'<w:rFonts w:ascii="Nirmala UI" w:hAnsi="Nirmala UI" w:cs="Nirmala UI"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
    )
    jc = '<w:pPr><w:jc w:val="center"/></w:pPr>' if center else ""
    return f'<w:p>{jc}<w:r><w:rPr>{props}</w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'


def _row(cells: list[str], bold: bool = False, header: bool = False) -> str:
    return (
        "<w:tr>"
        + ("<w:trPr><w:tblHeader/></w:trPr>" if header else "")
        + "".join(f'<w:tc><w:tcPr><w:tcW w:w="0" w:type="auto"/></w:tcPr>{_p(c, bold, 16)}</w:tc>' for c in cells)
        + "</w:tr>"
    )


def docx(table: Table, header: str) -> bytes:
    borders = "".join(
        f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        for s in ("top", "left", "bottom", "right", "insideH", "insideV")
    )
    rows = [_row([c.bn for c in table.columns], True, True)] + [
        _row([cell_text(c, r) for c in table.columns], bool(r.get("subtotal"))) for r in table.rows
    ]
    if table.totals:
        rows.append(_row(total_cells(table), True))
    body = (
        _p("বাংলাদেশ রেলওয়ে", True, 28, True) + _p(table.title_bn, True, 22, True) + _p(f"{header} {table.note_bn}".strip(), False, 18, True)
        + f'<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>{borders}</w:tblBorders></w:tblPr>' + "".join(rows) + "</w:tbl>"
        + '<w:sectPr><w:footerReference w:type="default" r:id="rId2"/><w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/><w:pgMar w:top="567" w:right="454" w:bottom="567" w:left="454" w:header="0" w:footer="284" w:gutter="0"/></w:sectPr>'
    )  # fmt: skip
    document = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {_NS}><w:body>{body}</w:body></w:document>'
    )
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        z.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        )
        z.writestr("word/document.xml", document)
        z.writestr("word/footer1.xml", FOOTER)
        z.writestr(
            "word/_rels/document.xml.rels",
            '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/></Relationships>',
        )
    return out.getvalue()


def render(table: Table, header: str, fmt: str) -> bytes:
    """Printed BR papers are Bangla, digits included: the period line and the store count are turned to Bangla digits
    here, so the report functions can write them with plain f-strings."""
    from dataclasses import replace

    from .numwords import bn_digits

    table = replace(table, note_bn=bn_digits(table.note_bn))
    return {"pdf": pdf, "xlsx": xlsx, "docx": docx}[fmt](table, bn_digits(header))
