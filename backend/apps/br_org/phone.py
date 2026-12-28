"""Bangladesh mobile numbers: one stored form, `01XXXXXXXXX` (docs/modules/br_org.md rule 8)."""

from __future__ import annotations

import re

_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_MOBILE = re.compile(r"^(?:\+?88)?(01[3-9]\d{8})$")


def normalise_mobile(raw: str) -> str | None:
    """`01730000228`, `+880 1730-000228` and `০১৭৩০০০০২২৮` all give `01730000228`; None if not a mobile."""
    match = _MOBILE.match(re.sub(r"[\s\-().]", "", raw.translate(_BANGLA_DIGITS)))
    return match.group(1) if match else None


def international(mobile: str) -> str:
    """`01730000228` to `+8801730000228`, the form SMS providers take."""
    return "+88" + mobile
