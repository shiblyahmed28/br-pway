"""br_reports: the public page behind the QR code of a challan or gate pass (14.2). It says whether the paper is
genuine and shows its number, date, store, number of lines and state. Never a name, never a quantity.

One plain HTML page without script, in the colours of docs/mockup/README.md, in Bangla and English (`?lang=en`)."""

from __future__ import annotations

from typing import Any

from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from core.common.fonts import font_faces

from .numwords import bn_digits

CSS = (
    "body{font:15px/1.6 PublicBangla,PublicLatin;margin:0;background:#EFF1F3;color:#17212A}"
    "header{background:#0F3B5C;color:#fff;border-bottom:4px solid #E3A32B;padding:14px 20px;display:flex;"
    "justify-content:space-between}header a{color:#fff}h1{font-size:18px;margin:0}"
    "main{max-width:560px;margin:20px auto;background:#fff;border:1px solid #CBD2D8;padding:20px 24px}"
    "h2{font-size:22px;margin:0 0 12px}h2 i{display:inline-block;width:12px;height:12px;border-radius:50%;"
    "margin-right:10px;background:#1C6796}h2.bad i{background:#B5341C}"
    "dl{display:grid;grid-template-columns:9em 1fr;gap:8px 12px;margin:0}dt{color:#54616C}dd{margin:0}"
)
WORDS: dict[str, dict[str, str]] = {
    "bn": {
        "title": "কাগজ যাচাই", "railway": "বাংলাদেশ রেলওয়ে", "other": "English",
        "challan": "আসল চালান", "gate_pass": "আসল গেট পাস", "void": "কাগজটি বাতিল হয়েছে",
        "unknown": "কাগজটি পাওয়া যায়নি",
        "unknown_text": "এই কোডে কোনো কাগজ নেই। কাগজটি আসল নয়, অথবা কোডটি ঠিকমতো স্ক্যান হয়নি।",
        "number": "নং", "date": "তারিখ", "store": "স্টোর", "lines": "মালের সারি", "state": "অবস্থা",
        "valid": "বহাল", "cancelled": "বাতিল",
    },
    "en": {
        "title": "Check of a paper", "railway": "Bangladesh Railway", "other": "বাংলা",
        "challan": "Genuine challan", "gate_pass": "Genuine gate pass", "void": "This paper was cancelled",
        "unknown": "Paper not found",
        "unknown_text": "No paper has this code. The paper is not genuine, or the code was not scanned well.",
        "number": "No.", "date": "Date", "store": "Store", "lines": "Lines", "state": "State",
        "valid": "Valid", "cancelled": "Cancelled",
    },
}  # fmt: skip


def _page(lang: str, heading: str, bad: bool, body: str) -> str:
    words = WORDS[lang]
    return str(
        format_html(
            "<!doctype html><html lang={}><head><meta charset=utf-8><meta name=robots content=noindex>"
            "<meta name=viewport content='width=device-width,initial-scale=1'><title>{}</title><style>{}</style></head>"
            "<body><header><h1>{}</h1><a href='?lang={}'>{}</a></header><main><h2 class='{}'><i></i>{}</h2>{}</main>"
            "</body></html>",
            lang,
            words["title"],
            mark_safe(font_faces("PublicLatin", "PublicBangla") + CSS),  # noqa: S308  (our own style sheet)
            words["railway"],
            "en" if lang == "bn" else "bn",
            words["other"],
            "bad" if bad else "",
            heading,
            body,
        )
    )


def found(facts: dict[str, Any], lang: str = "bn") -> str:
    """`facts`: what `services_papers.public_facts` lets out."""
    lang = lang if lang in WORDS else "bn"
    words = WORDS[lang]

    def digits(value: object) -> str:
        return bn_digits(value) if lang == "bn" else str(value)

    void = bool(facts["cancelled"])
    rows = (
        (words["number"], digits(facts["number"])),
        (words["date"], digits(facts["date"].strftime("%d/%m/%Y"))),
        (words["store"], facts["store_bn"] if lang == "bn" else facts["store_en"]),
        (words["lines"], digits(facts["lines"])),
        (words["state"], words["cancelled" if void else "valid"]),
    )
    body = format_html("<dl>{}</dl>", format_html_join("", "<dt>{}</dt><dd>{}</dd>", rows))
    return _page(lang, words["void"] if void else words[facts["kind"]], void, body)


def unknown(lang: str = "bn") -> str:
    lang = lang if lang in WORDS else "bn"
    return _page(lang, WORDS[lang]["unknown"], True, format_html("<p>{}</p>", WORDS[lang]["unknown_text"]))
