"""Bengali digits for documents made on the server."""

from __future__ import annotations

_BANGLA = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def bangla_digits(text: str) -> str:
    return text.translate(_BANGLA)


MONTHS_BN = (
    "জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
    "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর",
)  # fmt: skip
