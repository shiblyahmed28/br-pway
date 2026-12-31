"""Bangla letters stand where they belong in the PDF engine of Chrome too (pdfium)."""

from __future__ import annotations

import re
from pathlib import Path

import pypdfium2
import pytest

from core.common.fonts import font_faces
from core.common.pdf import steady, write_pdf

ROOT = Path(__file__).resolve().parents[3]


def test_a_step_at_the_end_moves_to_the_next_instruction():
    stream = [b"BT", b"/F 10 Tf", b"[<0183>0<00cf>0<>607.5<013e>-607] TJ", b"-1 Ts", b"[615.5<0113>] TJ", b"0 Ts",
              b"[<>-615<002c>0] TJ", b"ET", "q"]  # fmt: skip
    assert steady(stream) == [
        b"BT", b"/F 10 Tf", b"[<0183><00cf>607.5<013e>] TJ", b"-1 Ts", b"[8.5<0113>] TJ", b"0 Ts", b"[-615<002c>] TJ",
        b"ET", "q",
    ]  # fmt: skip


def test_the_step_follows_the_letter_size_and_ends_with_the_text():
    assert steady([b"/F 10 Tf", b"[<01>-100] TJ", b"/F 20 Tf", b"[<02>] TJ"])[-1] == b"[-50<02>] TJ"
    assert steady([b"/F 10 Tf", b"[<01>-100] TJ", b"1 0 0 1 5 5 Tm", b"[<02>] TJ"])[-1] == b"[<02>] TJ"
    assert steady([b"[<>5] TJ", b"[<02>] TJ"]) == [b"[5<02>] TJ"]


@pytest.mark.parametrize("word", ["ট্রেন", "ট্রলি", "ট্রাক", "ড্রেন"])
def test_the_letter_after_a_joined_one_does_not_fall_on_it(word):
    """`word` followed by a bar: the bar stands as far right as the width WeasyPrint reckoned for the word."""
    from weasyprint import HTML

    page = (
        f"<style>{font_faces('L', 'B')}@page{{size:100mm 40mm;margin:10mm}}body{{margin:0;font:20pt B,L}}"
        "span{display:inline-block}i{display:inline-block;width:2mm;height:10mm;background:#f00}</style>"
    )

    def ink(html: str) -> tuple[int, int]:
        image = pypdfium2.PdfDocument(write_pdf(HTML(string=page + html)))[0].render(scale=4).to_pil().convert("RGB")
        dark = [x for x in range(image.width) if any(sum(image.getpixel((x, y))) < 200 for y in range(image.height))]
        return dark[0], dark[-1]

    left, right = ink(f"<span>{word}</span>")
    margin = int(10 / 25.4 * 72 * 4)
    assert left >= margin - 6  # nothing hangs out on the left, as the tail of the letter did
    whole = pypdfium2.PdfDocument(write_pdf(HTML(string=page + f"<span>{word}</span><i></i>")))[0]
    image = whole.render(scale=4).to_pil().convert("RGB")
    red = [x for x in range(image.width) if image.getpixel((x, 150))[0] > 200 > image.getpixel((x, 150))[1] + 100]
    assert abs(red[0] - right) < 14  # the word fills the room it was given


def test_every_pdf_goes_through_this_writer():
    others = [
        str(p.relative_to(ROOT))
        for folder in ("apps", "core")
        for p in (ROOT / folder).rglob("*.py")
        if "tests" not in p.parts and p.name != "pdf.py" and re.search(r"\.write_pdf\(", p.read_text(encoding="utf-8"))
    ]
    assert others == []
