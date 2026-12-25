"""br_reports: the report catalogue (6.4). One registry of BR's reports: code, group, names, filters, formats and the
permission that opens it. A report is a function `run(user, organization, params) -> Table`; the three exporters
(`export.py`) and the JSON preview all read that one `Table`, so the figures are the same in every format."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from core.accounts.models import User
from core.organizations.models import Organization

FORMATS = ("json", "pdf", "xlsx", "docx")
GROUPS = ("stock", "transactions", "issues", "ledger", "forms")  # the cards of theme.html, reports
FILTERS = ("office", "pool", "grade", "q", "from", "to")


@dataclass(frozen=True)
class Column:
    key: str
    bn: str
    en: str
    kind: str = "text"  # text | qty | money | int | date


@dataclass
class Table:
    title_bn: str
    title_en: str
    columns: list[Column]
    rows: list[dict[str, Any]]  # a row with `subtotal: True` is a sum of rows above it (bold, not counted)
    totals: dict[str, Decimal] = field(default_factory=dict)  # by column key; printed as the last row
    note_bn: str = ""  # one line under the title (the period, a rule)


@dataclass
class Params:
    offices: list[str] = field(default_factory=list)
    pool: str = ""
    grade: str = ""
    q: str = ""
    day_from: date | None = None
    day_to: date | None = None
    state: str = ""  # reorder report: `below` or `out` (a dashboard tile; D-BR-069)
    stage: str = ""  # transfer report: one stage code, e.g. `IN_TRANSIT`


Run = Callable[[User, Organization, Params], Table]


@dataclass(frozen=True)
class Report:
    code: str
    group: str
    name_bn: str
    name_en: str
    desc_bn: str
    desc_en: str
    filters: tuple[str, ...]
    permission: str
    run: Run
    formats: tuple[str, ...] = FORMATS


REPORTS: dict[str, Report] = {}


def register(report: Report) -> Report:
    REPORTS[report.code] = report
    return report


def get(code: str) -> Report | None:
    return REPORTS.get(code)


def visible(user: User, organization: Organization, has_permission: Callable[[str], bool]) -> list[Report]:
    return [r for r in REPORTS.values() if has_permission(r.permission)]
