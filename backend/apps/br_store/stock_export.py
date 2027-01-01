# ruff: noqa: E501
"""br_store: Excel and PDF of the current stock (4.8). The PDF is a Bangla table; the Excel keeps raw numbers."""

from __future__ import annotations

import io
from typing import Any

from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from openpyxl import Workbook

from core.common.fonts import font_faces
from core.common.pdf import write_pdf

COLUMNS = (
    "office",
    "item_code",
    "item_name_en",
    "pool",
    "grade",
    "unrestricted",
    "reserved",
    "quality",
    "blocked",
    "returns",
    "in_transfer",
    "on_hand",
    "sanction_scale",
    "reorder_level",
    "value",
)
HEADERS_BN = (
    "অফিস",
    "কোড",
    "আইটেম",
    "ক্যাটাগরি",
    "অবস্থা",
    "বিধিনিষেধহীন",
    "সংরক্ষিত",
    "মান পরিদর্শন",
    "অবরুদ্ধ",
    "ফেরত",
    "স্থানান্তরে",
    "মোট",
    "অনুমোদিত স্কেল",
    "রিঅর্ডার",
    "মূল্য (৳)",
)
_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def _plain(value: Any) -> Any:
    return float(value) if hasattr(value, "quantize") else ("" if value is None else value)


def xlsx(rows: list[dict[str, Any]]) -> bytes:
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Stock")
    sheet.append(list(COLUMNS))
    for r in rows:
        sheet.append([_plain(r[c]) for c in COLUMNS])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def pdf(rows: list[dict[str, Any]]) -> bytes:
    from weasyprint import HTML  # loads Pango: only when a PDF is asked for

    def show(v: Any) -> str:
        return "" if v is None else (f"{v.normalize():f}" if hasattr(v, "normalize") else str(v)).translate(_DIGITS)

    css = (
        "@page{size:A4 landscape;margin:10mm}body{font-family:StockBangla,StockLatin;font-size:8pt}table{width:100%;border-collapse:collapse}"
        "th,td{border:1px solid #000;padding:1mm}td.n{text-align:right}"
    )
    head = format_html_join("", "<th>{}</th>", ((h,) for h in HEADERS_BN))
    cells = ("office", "item_code", "item_name_bn", "pool", "grade", *COLUMNS[5:])
    body = format_html_join(
        "",
        "<tr>{}</tr>",
        ((format_html_join("", "<td>{}</td>", ((show(r[c]),) for c in cells)),) for r in rows),
    )
    doc = format_html(
        "<!doctype html><html lang=bn><head><meta charset=utf-8><style>{}</style></head><body><h3>বর্তমান মজুদ</h3><table><thead><tr>{}</tr></thead><tbody>{}</tbody></table></body></html>",
        mark_safe(font_faces("StockLatin", "StockBangla") + css),  # noqa: S308  (our own style sheet)
        head,
        body,
    )
    return write_pdf(HTML(string=str(doc)))
