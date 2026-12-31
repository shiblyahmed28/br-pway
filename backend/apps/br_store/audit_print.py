# ruff: noqa: E501
"""br_store: the printed count sheet of a physical audit (4.7). A BR paper is always in Bangla (rule 10), digits too."""

from __future__ import annotations

from decimal import Decimal

from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from apps.br_items.selectors import unit_bn
from core.common.fonts import font_faces
from core.common.lengths import format_ft_in
from core.common.pdf import write_pdf

from .models import AuditLine, AuditSheet

_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
CSS = (
    "@page{size:A4 landscape;margin:12mm}body{font-family:AuditBangla,AuditLatin;font-size:11pt;color:#000}"
    "h1{font-size:15pt;text-align:center;margin:0}h2{font-size:12pt;text-align:center;margin:2mm 0 4mm}"
    "table{width:100%;border-collapse:collapse}th,td{border:1px solid #000;padding:2mm;vertical-align:top}"
    "td.n,th.n{text-align:right}.facts td{border:0;padding:1mm 0}.signs{display:flex;justify-content:space-between;margin-top:18mm}"
    ".signs div{border-top:1px solid #000;padding-top:1mm;min-width:55mm;text-align:center}"
)


def bn(value: object) -> str:
    return str(value).translate(_DIGITS)


def _qty(line: AuditLine, value: Decimal) -> str:
    """Rails in feet and inches, everything else as a number, in Bangla digits."""
    return bn(format_ft_in(value) if line.item.base_uom.display_format == "ft-in" else f"{value.normalize():f}")


def _counted(line: AuditLine) -> tuple[str, str, str]:
    """The three cells to fill by hand on a fresh sheet; filled in once the count is entered (4.7)."""
    if line.counted_qty is None:
        return "", "", ""
    gap = line.counted_qty - line.system_qty
    return (
        _qty(line, line.counted_qty),
        _qty(line, gap) if gap else bn("0"),
        line.reason_bn,
    )


def html(sheet: AuditSheet) -> str:
    lines = list(sheet.lines.select_related("item__base_uom", "pool", "grade").order_by("pool__code", "item__code"))
    rows = format_html_join(
        "",
        "<tr><td class=n>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td class=n>{}</td><td class=n>{}</td><td class=n>{}</td><td>{}</td></tr>",
        (
            (
                bn(n),
                x.item.code,
                x.item.name_bn,
                unit_bn(x.item.base_uom),
                x.pool.name_bn,
                x.grade.name_bn,
                _qty(x, x.system_qty),
                *_counted(x),
            )
            for n, x in enumerate(lines, start=1)
        ),
    )
    return str(
        format_html(
            "<!doctype html><html lang=bn><head><meta charset=utf-8><title>{}</title><style>{}</style></head><body>"
            "<h1>বাংলাদেশ রেলওয়ে</h1><h2>মজুদ যাচাই গণনা শিট</h2>"
            "<table class=facts><tr><td>যাচাই নং: {}</td><td>অফিস: {}</td><td>শুরুর তারিখ: {}</td></tr>"
            "<tr><td colspan=3>দল: {}</td></tr></table>"
            "<table><thead><tr><th>ক্রম</th><th>কোড</th><th>আইটেম</th><th>একক</th><th>ক্যাটাগরি</th><th>অবস্থা</th>"
            "<th class=n>সিস্টেমে</th><th class=n>গুনে পাওয়া</th><th class=n>পার্থক্য</th><th>কারণ</th></tr></thead>"
            "<tbody>{}</tbody></table>"
            "<div class=signs><div>স্টোর কিপার</div><div>স্টোর ইনচার্জ</div><div>প্রতিনিধি</div></div></body></html>",
            sheet.ref_no,
            mark_safe(font_faces("AuditLatin", "AuditBangla") + CSS),  # noqa: S308  (our own style sheet)
            sheet.ref_no,
            sheet.office.display_code,
            bn(sheet.started_at.astimezone().strftime("%d/%m/%Y")),
            sheet.team_bn or "—",
            rows,
        )
    )


def pdf(sheet: AuditSheet) -> bytes:
    from weasyprint import HTML  # loads Pango: only when a PDF is asked for

    return write_pdf(HTML(string=html(sheet)))
