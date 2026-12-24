"""br_reports: run a catalogued report for a caller (6.4)."""

from __future__ import annotations

from datetime import date
from typing import Any

from apps.br_org import selectors as org_selectors
from core.accounts.models import User
from core.common.exceptions import NotFoundError, ValidationFailed
from core.organizations.models import Organization

from . import reports_stock  # noqa: F401  (registers the stock group)
from .catalogue import Params, Report, Table, get


def _day(raw: str, field: str) -> date | None:
    if not raw:
        return None
    try:
        day = date.fromisoformat(raw)
        if not 2000 <= day.year <= 2100:
            raise ValueError(raw)
        return day
    except ValueError:
        raise ValidationFailed(
            "Enter a date like 2026-12-17.",
            message_bn="তারিখ লিখুন, যেমন ২০২৬-১২-১৭।",
            details=[{"field": field, "code": "date", "message": "Not a date."}],
        ) from None


def params_from(query: Any) -> Params:
    offices = [x for x in str(query.get("office", "")).split(",") if x]
    start, end = _day(str(query.get("from", "")), "from"), _day(str(query.get("to", "")), "to")
    if start and end and start > end:
        raise ValidationFailed(
            "The first day is after the last day.",
            message_bn="শুরুর তারিখ শেষ তারিখের পরে।",
            details=[{"field": "from", "code": "range", "message": "From is after to."}],
        )
    return Params(
        offices=offices, pool=str(query.get("pool", "")), grade=str(query.get("grade", "")), q=str(query.get("q", "")),
        day_from=start, day_to=end, state=str(query.get("state", "")), stage=str(query.get("stage", "")).upper(),
    )  # fmt: skip


def report_for(code: str, has_permission: Any) -> Report:
    """A report the caller may open; one they may not, or that does not exist, is 404."""
    report = get(code)
    if report is None or not has_permission(report.permission):
        raise NotFoundError()
    return report


def header_for(user: User, organization: Organization, report: Report, params: Params) -> str:
    """The office line under the Bangla title: the offices asked for, or the caller's stores."""
    offices = org_selectors.office_qs(user, organization, report.permission).filter(warehouse__isnull=False)
    if params.offices:
        offices = offices.filter(key__in=params.offices)
    names = list(offices.order_by("key").values_list("name_bn", flat=True))
    return ", ".join(names) if 0 < len(names) <= 3 else (f"{len(names)}টি স্টোর" if names else "")


def run(user: User, organization: Organization, report: Report, params: Params) -> Table:
    return report.run(user, organization, params)
