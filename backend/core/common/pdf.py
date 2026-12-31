"""Writing a PDF so that every viewer draws Bangla right.

WeasyPrint places letters such as "ট্র" with a step back at the end of a text instruction (`[<013e>-607] TJ`). The PDF
engine of Chrome drops a step that stands last, so "ট্রেন" and "ট্রলি" came out with overlapping letters. Here such a
step is moved to the start of the next instruction, which means the same and is read by all of them."""

from __future__ import annotations

import re
from typing import Any

PART = re.compile(rb"<([0-9a-fA-F]*)>|(-?\d*\.?\d+(?:e-?\d+)?)")


def _shown(item: bytes, carried: float) -> tuple[bytes | None, float]:
    """One `[...] TJ` with the carried step in front and without its own last step, and that step."""
    out: list[bytes] = []
    step = carried
    for letters, number in PART.findall(item[1:-4]):
        if number:
            step += float(number)
        elif letters:
            if step:
                out.append(f"{step:.4f}".rstrip("0").rstrip(".").encode())
            out.append(b"<" + letters + b">")
            step = 0.0
    return (b"[" + b"".join(out) + b"] TJ" if out else None), step


def steady(stream: list[Any]) -> list[Any]:
    """The instructions of one page with no step at the end of a text instruction."""
    out: list[Any] = []
    carried, size = 0.0, 0.0  # a step is counted in thousandths of the letter size
    for item in stream:
        if isinstance(item, bytes):
            if item.startswith(b"[") and item.endswith(b"] TJ"):
                item, carried = _shown(item, carried)
                if item is None:
                    continue
            elif item.endswith(b" Tf"):
                new = float(item.split()[-2])
                carried = carried * size / new if new else 0.0
                size = new
            elif item in (b"BT", b"ET") or item.endswith((b" Tm", b" Td", b" T*")):
                carried = 0.0  # the next text says itself where it stands
        out.append(item)
    return out


def _finish(_document: Any, pdf: Any) -> None:
    for item in pdf.objects:
        if isinstance(getattr(item, "stream", None), list):
            item.stream = steady(item.stream)


def write_pdf(source: Any) -> bytes:
    """The PDF of a WeasyPrint `HTML` or `Document`. Every PDF of the system is written here."""
    return bytes(source.write_pdf(finisher=_finish))
