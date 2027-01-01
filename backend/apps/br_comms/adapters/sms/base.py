"""The SMS adapter interface and the Bangla-aware segment counter."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from .. import NotConfigured  # noqa: F401  (re-exported for the providers)

# GSM 03.38 basic set (one septet each) and its extension table (two septets each). Anything else, Bangla included,
# sends the whole message as UCS-2.
_GSM_BASIC = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
_GSM_EXTENDED = set("^{}\\[~]|€\f")


@dataclass(frozen=True)
class SegmentCount:
    encoding: str  # GSM7 or UCS2
    length: int  # characters (UCS-2) or septets (GSM7)
    parts: int
    per_part: int  # room in each part of a multi-part message


def count_segments(text: str) -> SegmentCount:
    """How many SMS parts `text` takes. UCS-2 (any Bangla): 70 characters in a single message, 67 in each part of a
    longer one. GSM 7-bit: 160 and 153. Characters outside the basic plane count twice in UCS-2 (surrogate pair)."""
    if all(c in _GSM_BASIC or c in _GSM_EXTENDED for c in text):
        length = sum(2 if c in _GSM_EXTENDED else 1 for c in text)
        single, multi, encoding = 160, 153, "GSM7"
    else:
        length = sum(2 if ord(c) > 0xFFFF else 1 for c in text)
        single, multi, encoding = 70, 67, "UCS2"
    if length == 0:
        return SegmentCount(encoding, 0, 0, single)
    if length <= single:
        return SegmentCount(encoding, length, 1, single)
    return SegmentCount(encoding, length, -(-length // multi), multi)


@dataclass(frozen=True)
class SmsResult:
    status: str  # MOCKED, SENT or FAILED
    provider: str
    provider_id: str = ""
    parts: int = 1
    error: str = ""
    retry: bool = True  # after FAILED: false when a second try cannot help or could send the message twice


class SmsAdapter(ABC):
    name = ""

    def missing(self) -> list[str]:
        """The `.env` names that must be filled before this provider can send."""
        return []

    @abstractmethod
    def send(self, to: str, text: str, sender: str) -> SmsResult:
        """Send one SMS. `to` is `+8801XXXXXXXXX`. Real providers raise `NotConfigured` until their keys are set."""
