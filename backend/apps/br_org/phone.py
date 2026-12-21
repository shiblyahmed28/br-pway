"""Bangladesh mobile numbers: one stored form, `+8801XXXXXXXXX` (docs/modules/br_org.md rule 8)."""

from __future__ import annotations

import re

_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_LOCAL = re.compile(r"^01[3-9]\d{8}$")  # 01XXXXXXXXX
_INTL = re.compile(r"^(?:\+?880)(1[3-9]\d{8})$")  # +8801XXXXXXXXX or 8801XXXXXXXXX


def normalise_mobile(raw: str) -> str | None:
    """`01730000228`, `+880 1730-000228` and `০১৭৩০০০০২২৮` all give `+8801730000228`; None if not a mobile."""
    text = raw.translate(_BANGLA_DIGITS)
    text = re.sub(r"[\s\-().]", "", text)
    if _LOCAL.match(text):
        return "+880" + text[1:]
    match = _INTL.match(text)
    return "+880" + match.group(1) if match else None


def local_form(mobile: str) -> str:
    """`+8801730000228` to `01730000228` (the sign-in name of a person who has no e-mail)."""
    return "0" + mobile.removeprefix("+880")
