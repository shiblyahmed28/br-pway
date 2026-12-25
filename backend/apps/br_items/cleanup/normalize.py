# ruff: noqa: RUF001
"""Clean-up of the pilot item list (docs/data/items-526-raw.tsv): one normal form per item name, pool and grade from the
category and condition columns, and the attributes that can be read out of a name. Pure functions: nothing here reads
or writes the database, so the rules are easy to test and to change."""

from __future__ import annotations

import itertools
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from difflib import SequenceMatcher

# ---------------------------------------------------------------- the variant table (docs/modules/br_items.md)
# Replaced in this order. Each pair is (wrong or variant spelling, the spelling BR keeps).
VARIANTS: tuple[tuple[str, str], ...] = (
    ("ফসি প্লটে", "ফিস প্লেট"),  # a broken sequence of the source file
    ("ফিসপ্লেট", "ফিস প্লেট"),
    ("ডগস্পাইকস", "ডগ স্পাইকস"),
    ("কাটপিছ", "কাট পিছ"),
    ("স্লীপার", "স্লিপার"),
    ("স্প্রীং", "স্প্রিং"),
    ("ষ্ট", "স্ট"),  # ইলাষ্টিক → ইলাস্টিক, ষ্টক → স্টক
)
DASHES = "‐‑‒–—―−"  # hyphen variants other than the ASCII one
SECTION_WORD = "পাঃ"  # "pound" (rail weight per yard): the section is written `৭৫ পাঃ এ`
CONDITION_IN_NAME = re.compile(r"\s*\((?:new|s/h|u/s)\)\s*$", re.IGNORECASE)

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


@dataclass
class NormalName:
    name: str
    condition: str | None = None  # NEW, SH or US when the name itself carried one
    notes: list[str] = field(default_factory=list)


def normalize_name(raw: str) -> NormalName:
    """NFC; one space; one kind of hyphen; `পাঃ - এ` → `পাঃ এ`; the variant table; a doubled name halved; a trailing
    condition moved out of the name."""
    notes: list[str] = []
    text = unicodedata.normalize("NFC", raw)
    for dash in DASHES:
        text = text.replace(dash, "-")
    text = text.replace("\u200c", "").replace("\u200d", "").replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    for wrong, right in VARIANTS:
        if wrong in text:
            text = text.replace(wrong, right)
            notes.append("spelling")
    text = re.sub(rf"{SECTION_WORD}\s*-\s*", f"{SECTION_WORD} ", text)  # `পাঃ - এ`, `পাঃ -আর`
    text = re.sub(rf"(\d)\s*{SECTION_WORD}", rf"\1 {SECTION_WORD}", text)  # `৭৫পাঃ` → `৭৫ পাঃ`
    text = re.sub(r"\(\s+", "(", text)  # `( ১:১২)` → `(১:১২)`
    text = re.sub(r"\s+\)", ")", text)
    text = re.sub(r"(?<=[^\s(])\(", " (", text)  # `এ(১:১২)` → `এ (১:১২)`
    text = re.sub(r"(?<=\d:\d)(?=\d/\d)", " ", text)  # `১:৮১/২` → `১:৮ ১/২` (a whole number then a fraction)
    text = re.sub(r"(?<=”)(?=\S)", " ", text)  # `৬”ডায়া` → `৬” ডায়া`
    text = re.sub(r"\s+", " ", text).strip()
    condition = None
    found = CONDITION_IN_NAME.search(text)
    if found:
        condition = {"new": "NEW", "s/h": "SH", "u/s": "US"}[found.group().strip(" ()").lower()]
        text = text[: found.start()].strip()
        notes.append("condition in name")
    halves = _halved(text)
    if halves:
        text = halves
        notes.append("doubled name")
    return NormalName(text, condition, notes)


def same_text(a: str, b: str) -> bool:
    """Equal once the Unicode form and the spaces are the same (a spelling that only differs in bytes is no variant)."""
    return (
        re.sub(r"\s+", " ", unicodedata.normalize("NFC", a)).strip()
        == re.sub(r"\s+", " ", unicodedata.normalize("NFC", b)).strip()
    )


def _halved(text: str) -> str | None:
    """`X X` where both halves are equal."""
    words = text.split(" ")
    if len(words) >= 2 and len(words) % 2 == 0 and words[: len(words) // 2] == words[len(words) // 2 :]:
        return " ".join(words[: len(words) // 2])
    return None


# ---------------------------------------------------------------- pool and grade
POOL_BY_CATEGORY = {
    "ইমপ্রেস স্টক": "IMP",
    "এস এ রিটার্ন স্টক": "SAR",
    "কনজিউমেবল স্টক": "CON",
    "পেটি স্টক": "PET",
    "রিলিফ ট্রেন স্টক": "RLF",
}
GRADE_BY_CONDITION = {"(new)": "NEW", "(s/h)": "SH", "(u/s)": "US"}


def _category_key(raw: str) -> str:
    text = normalize_name(raw).name
    return text.replace("রির্টান", "রিটার্ন")  # the source spells the return pool with a broken sequence


def map_pool(category: str) -> str | None:
    """The pool code of a category text, or None when it is not one of the five."""
    return POOL_BY_CATEGORY.get(_category_key(category))


def map_grade(condition: str) -> tuple[str, bool]:
    """(grade code, flagged). `[NULL]` and anything unknown is NEW and flagged for the person who approves."""
    key = re.sub(r"\s+", "", condition.strip().lower())
    grade = GRADE_BY_CONDITION.get(key)
    return (grade, False) if grade else ("NEW", True)


# ---------------------------------------------------------------- attributes read out of the name
GAUGE_WORDS = (("ডিজি", "DG"), ("এমজি", "MG"), ("বিজি", "BG"))
# `৭৫ পাঃ এ`, `৬০ পাঃ আর`, `৬০ আর` after a section: the weight, then A or R (the pattern is run on the digit-folded name)
SECTION_RE = re.compile(rf"(\d+)\s*(?:{SECTION_WORD})?\s*[-/]?\s*(এ|আর)(?![\u0980-\u09ff])")


def _fold_digits(text: str) -> str:
    return text.translate(BN_DIGITS)


def extract_gauge(name: str) -> str:
    """MG, BG or DG from the words in the name; `ডিজি-এমজি` (dual) is DG; none is NA."""
    folded = name.replace("-", " ")
    for word, code in GAUGE_WORDS:
        if word in folded:
            return code
    for code in ("DG", "MG", "BG"):
        if re.search(rf"\b{code}\b", name):
            return code
    return "NA"


def extract_rail_section(name: str) -> str:
    """`50`, `60R`, `75R`, `75A`, `90A`, `BS`, `ISR` or empty. A name that mentions two sections (a combination
    fish plate) gives empty: the person who approves chooses."""
    sections = {
        f"{weight}{'A' if kind == 'এ' else 'R'}" if weight != "50" else "50"
        for weight, kind in SECTION_RE.findall(_fold_digits(name))
        if weight in ("50", "60", "75", "90")
    }
    if not sections:
        folded = _fold_digits(name)
        if re.search(rf"\b50\s*{SECTION_WORD}", folded):
            sections.add("50")
        elif re.search(r"\bISR\b", name):
            sections.add("ISR")
        elif re.search(r"\bBS\b", name):
            sections.add("BS")
    return sections.pop() if len(sections) == 1 else ""


def guess_unit(name: str) -> str:
    """A unit code of the BR masters: a rail by the foot, oil by the litre, a set, else a number."""
    words = name.split(" ")
    if words[0] == "রেল" and len(words) >= 2 and _fold_digits(words[1]).isdigit() and len(words) <= 5:
        return "FT"
    if any(w in ("তেল", "ওয়েল") for w in words):
        return "LITRE"
    if "সেট" in words or "(সেট)" in words:
        return "SET"
    return "NOS"


# the item group: one core category per group (sku prefix PW-<GROUP>), by the first word that matches
GROUPS = (
    ("RAIL", "রেল", "Rails", ("রেল",)),
    ("SLPR", "স্লিপার", "Sleepers", ("স্লিপার",)),
    ("FISH", "ফিস প্লেট ও বোল্ট", "Fish plates and bolts", ("ফিস",)),
    ("PNC", "পয়েন্টস ও ক্রসিং", "Points and crossings", ("পয়েন্টস", "ক্রসিং", "টাং", "স্ট্রেছারবার", "স্টেছারবার")),
    (
        "FAST",
        "ফাস্টেনিং",
        "Fastenings",
        (
            "স্পাইকস",
            "ক্লিপ",
            "চেয়ার",
            "প্যাড",
            "লাইনার",
            "বোল্ট",
            "বোল্টস",
            "বিয়ারিং",
            "কেন্টেড",
            "ব্লক",
            "ডিস্টেন্স",
            "ডিসটেন্স",
            "টাম্বলার",
            "এ্যাংকর",
        ),
    ),
)
GROUPS_BY_CODE = tuple((code, bn, en) for code, bn, en, _ in GROUPS)
DEFAULT_GROUP = ("MISC", "বিবিধ সামগ্রী", "Other materials")
GROUPS_BY_CODE = (*GROUPS_BY_CODE, DEFAULT_GROUP)


def guess_group(name: str) -> tuple[str, str, str]:
    """(code, name_bn, name_en) of the item group."""
    words = name.split(" ")
    for code, bn, en, keys in GROUPS:
        if any(any(w.startswith(k) for k in keys) for w in words[:3]):
            return code, bn, en
    return DEFAULT_GROUP


# words that make two otherwise equal names different items: rail section, gauge, new, oversize
_TELLING = frozenset(("এ", "আর", "বি", "সি", "ডি", "বিজি", "এমজি", "ডিজি", "নতুন", "অবসাইজ"))
_NUMBERS = re.compile(r"[0-9০-৯A-Za-z]+")
_SIGNS = re.compile(r"[^\w\u0980-\u09FF]+")
SIMILAR = 0.88


def similar_names(names: Iterable[str]) -> dict[str, list[str]]:
    """Names that differ only by a letter or a sign, so perhaps one item spelled twice: the same numbers, section and
    gauge, and nearly the same letters. Only a hint for the reviewer, nothing is merged by it (D-BR-104)."""
    alike: dict[tuple[str, ...], list[tuple[str, str, list[str]]]] = {}
    times = Counter(names)
    for name in times:
        words = [w for w in _SIGNS.split(name) if w]
        numbers = tuple(sorted(_NUMBERS.findall(name)))
        alike.setdefault(numbers, []).append((name, "".join(words), sorted(w for w in words if w in _TELLING)))
    found = {name: [name] for name, n in times.items() if n > 1}  # two groups of one name: the surest pair
    for group in alike.values():
        for (a, text_a, telling_a), (b, text_b, telling_b) in itertools.combinations(group, 2):
            same = text_a == text_b
            if same or (telling_a == telling_b and SequenceMatcher(None, text_a, text_b).ratio() >= SIMILAR):
                found.setdefault(a, []).append(b)
                found.setdefault(b, []).append(a)
    return found
