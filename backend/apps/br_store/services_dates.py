"""br_store: the real date of a paper and the day it counts on (docs/WORKFLOW.md, "Real date and late entry").

A paper has the day it happened and the day it was entered. It counts on the day it happened. When the return of that
month is submitted already, it counts on the day it is posted, with the remark "late entry, <date>". A date to come is
refused; one that lies more than `br.entry.late_reason_days` days back needs a reason. That no earlier day may end below
zero is checked where stock is posted (`inventory/services/posting.py`)."""

from __future__ import annotations

from datetime import date
from typing import Any

from django.utils import timezone

from apps.br_org.models import Office
from apps.br_org.rules import setting
from core.common.digits import MONTHS_BN, bangla_digits
from core.common.exceptions import ValidationFailed

LATE_RULE = "br.entry.late_reason_days"
REASON_MAX = 300


def _invalid(field: str, en: str, bn: str, code: str) -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def read(raw: Any, field: str) -> date:
    """The day something happened, in Dhaka; empty is today."""
    today = timezone.localdate()
    if raw in (None, ""):
        return today
    try:
        day = date.fromisoformat(str(raw))
    except ValueError:
        raise _invalid(field, "Enter a date like 2026-12-17.", "তারিখ লিখুন, যেমন ২০২৬-১২-১৭।", "date") from None
    if day > today:
        raise _invalid(field, "The date cannot be in the future.", "ভবিষ্যতের তারিখ দেওয়া যায় না।", "future_date")
    return day


def late_days(office: Office) -> int:
    return int(setting(LATE_RULE, office))


def reason(office: Office, day: date, raw: Any, field: str) -> str:
    """Why it is entered so late. Needed when the day lies further back than the setting allows; else kept as given."""
    text = str(raw or "").strip()[:REASON_MAX]
    allowed = late_days(office)
    if not text and (timezone.localdate() - day).days > allowed:
        raise _invalid(
            field,
            f"This is entered more than {allowed} days late. Say why.",
            f"{bangla_digits(str(allowed))} দিনের বেশি দেরিতে লেখা হচ্ছে। কারণ লিখুন।",
            "late_reason_required",
        )
    return text


def counts_on(office: Office, day: date) -> date:
    """The day itself, or today when the return of that month is submitted, or of a later one: its opening stock is what
    the month before ended with."""
    from apps.br_reports import lock

    last = max(lock.locked_months(office), default=(0, 0))
    return timezone.localdate() if (day.year, day.month) <= last else day


def counting_day(office: Office, day: date) -> date:
    """`counts_on` for a paper that is sent or posted: refused when the month it falls in is submitted too."""
    from apps.br_reports import lock

    found = counts_on(office, day)
    lock.assert_open(office, found)
    return found


def late_remark(real_date: date, counts_on: date) -> dict[str, str]:
    """The remark of an entry that counts later than it happened; empty words when it counts on its own day."""
    if real_date == counts_on:
        return {"bn": "", "en": ""}
    day, year = str(real_date.day), str(real_date.year)
    return {
        "bn": f"বিলম্বিত এন্ট্রি, {bangla_digits(day)} {MONTHS_BN[real_date.month - 1]} {bangla_digits(year)}",
        "en": f"late entry, {day} {real_date:%B} {year}",
    }
