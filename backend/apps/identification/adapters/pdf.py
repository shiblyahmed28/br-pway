"""Labels as HTML, and as a PDF made from that HTML (WeasyPrint). Fonts come from this app's `fonts/` folder and are
put into the page as data URIs, so nothing is fetched from anywhere (air-gapped installs)."""

from __future__ import annotations

import base64
from collections.abc import Sequence
from functools import lru_cache
from html import escape
from pathlib import Path

from ..models import LabelLanguage, LabelTemplate, Layout, Symbology
from ..services.codes import code128_svg, printable_in_code128, qr_svg
from . import Label

FONTS = Path(__file__).resolve().parent.parent / "fonts"
FACES = (
    ("LabelLatin", "inter-latin-wght-normal.woff2", "100 900"),
    ("LabelBangla", "noto-sans-bengali-bengali-400-normal.woff2", "400"),
    ("LabelBangla", "noto-sans-bengali-bengali-700-normal.woff2", "700"),
)


def _data(mime: str, content: bytes) -> str:
    return f"data:{mime};base64,{base64.b64encode(content).decode()}"


@lru_cache(maxsize=1)
def _faces() -> str:
    return "".join(
        f"@font-face{{font-family:{family};font-weight:{weight};"
        f"src:url({_data('font/woff2', (FONTS / name).read_bytes())}) format('woff2')}}"
        for family, name, weight in FACES
    )


def _lines(template: LabelTemplate, label: Label, field: str) -> list[str]:
    pair = label.text.get(field)
    if not pair:
        return []
    en, bn = pair
    if template.language == LabelLanguage.EN:
        return [en]
    if template.language == LabelLanguage.BN:
        return [bn]
    return [en] if en == bn else [en, bn]


def _one(template: LabelTemplate, label: Label) -> str:
    names = _lines(template, label, "name") if "name" in template.fields else []
    rest = [
        line for field in template.fields if field != "name" for line in _lines(template, label, field)
    ]  # fmt: skip
    pictures = ""
    bars = template.symbology in (Symbology.CODE128, Symbology.BOTH) and printable_in_code128(label.value)
    if bars:
        pictures += f'<img class="bars" src="{_data("image/svg+xml", code128_svg(label.value))}" alt="">'
    if template.symbology in (Symbology.QR, Symbology.BOTH) or not bars:
        pictures += f'<img class="qr" src="{_data("image/svg+xml", qr_svg(label.qr))}" alt="">'
    return (
        "".join(f'<div class="name">{escape(x)}</div>' for x in names)
        + f'<div class="codes">{pictures}</div>'
        + '<div class="text">' + " · ".join(escape(x) for x in rest) + "</div>"
    )  # fmt: skip


def html(template: LabelTemplate, labels: Sequence[Label], *, zoom: float = 1) -> str:
    """`zoom` only enlarges or shrinks what a screen shows; a printed page stays in millimetres."""
    width, height = float(template.width_mm), float(template.height_mm)
    sheet = template.layout == Layout.SHEET
    page_w, page_h = (210.0, 297.0) if sheet else (width, height)
    columns, rows = (template.columns, template.rows) if sheet else (1, 1)
    left, top = (page_w - columns * width) / 2, (page_h - rows * height) / 2
    size = min(max(height / 11, 1.9), 3.6)  # text, in mm
    pages = []
    for start in range(0, len(labels), columns * rows):
        cells = "".join(
            f'<div class="label" style="left:{left + (n % columns) * width:.2f}mm;'
            f'top:{top + (n // columns) * height:.2f}mm">{_one(template, label)}</div>'
            for n, label in enumerate(labels[start : start + columns * rows])
        )
        pages.append(f'<div class="page">{cells}</div>')
    return (
        '<!doctype html><html><head><meta charset="utf-8"><style>'
        f"{_faces()}@page{{size:{page_w}mm {page_h}mm;margin:0}}"
        "html,body{margin:0;padding:0}body{font-family:LabelLatin,LabelBangla;color:#000;background:#fff}"
        f".page{{position:relative;width:{page_w}mm;height:{page_h - 0.1:.2f}mm;overflow:hidden;break-after:page}}"
        ".page:last-child{break-after:auto}"
        f".label{{position:absolute;width:{width - 3:.2f}mm;height:{height - 2:.2f}mm;padding:1mm 1.5mm;"
        f"overflow:hidden;text-align:center;font-size:{size:.2f}mm;line-height:1.25}}"
        ".name{font-weight:700;white-space:nowrap;overflow:hidden}"
        f".codes{{height:{height * 0.42:.2f}mm;display:flex;justify-content:center;align-items:center;gap:2mm}}"
        f".bars{{height:{height * 0.42:.2f}mm;max-width:{width - 4:.2f}mm;min-width:0}}"
        f".qr{{height:{height * 0.42:.2f}mm;width:{height * 0.42:.2f}mm;flex:none}}"
        f".text{{font-size:{size * 0.85:.2f}mm}}"
        f"@media screen{{body{{zoom:{zoom:.2f}}}}}"
        "</style></head><body>" + "".join(pages) + "</body></html>"
    )  # fmt: skip


def pdf(template: LabelTemplate, labels: Sequence[Label]) -> bytes:
    from weasyprint import HTML  # loads Pango: only when a PDF is asked for

    return bytes(HTML(string=html(template, labels)).write_pdf())
