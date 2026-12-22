"""br_reports: the month lock of a submitted return. Light on imports so any BR posting path can ask it."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from core.common.exceptions import ValidationFailed

DHAKA = ZoneInfo("Asia/Dhaka")


def locked_months(office: Any) -> set[tuple[int, int]]:
    from .models import MonthlyReturn, ReturnStatus

    rows = MonthlyReturn.objects.filter(
        office=office, status__in=(ReturnStatus.LOCKED, ReturnStatus.REOPEN_REQUESTED)
    ).values_list("year", "month")
    return set(rows)


def assert_open(office: Any, when: date | datetime) -> None:
    """Refuse a posting or a document dated in a month that the office has submitted and locked."""
    day = when.astimezone(DHAKA).date() if isinstance(when, datetime) else when
    if (day.year, day.month) in locked_months(office):
        raise ValidationFailed(
            "This month's return is submitted and locked. Ask the DEN to re-open it.",
            message_bn="এই মাসের রিটার্ন জমা হয়ে লক হয়েছে। ডিইএন-কে পুনরায় খুলতে বলুন।",
            details=[{"field": "date", "code": "month_locked", "message": "The month is locked."}],
        )


def on_posted(txn: Any, original: Any, actor: Any) -> None:
    """Runs inside every core posting: a store whose month is locked takes no posting dated in that month."""
    from apps.br_org.models import Office

    office = Office.objects.filter(warehouse_id=txn.warehouse_id).first()
    if office is not None and txn.posted_at is not None:
        assert_open(office, txn.posted_at)
