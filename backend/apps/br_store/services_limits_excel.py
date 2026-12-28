"""br_store: the limits as an Excel file, out and in (13.2). The file that goes out can be changed and brought in again.

Bringing in is all or nothing: one wrong row stops the file, and the report names each. A row whose limit is there
already changes its numbers, any other row adds one; nothing is removed. With `save` off the same report says what would
happen, for the check page."""

from __future__ import annotations

import io
from itertools import islice
from typing import Any

from django.db import transaction
from openpyxl import Workbook, load_workbook

from apps.br_org.models import Employee, Office
from apps.br_org.phone import normalise_mobile
from apps.inventory.models import StockPool
from apps.masterdata.models import Item
from core.accounts.models import User
from core.common.exceptions import ValidationFailed
from core.organizations.models import Organization

from . import selectors_limits, services_limits
from .models import LimitPost, PostLimit
from .services_limits import _invalid

HEAD = ("store", "post", "person_mobile", "item_code", "category", "per_issue", "per_month")
NAMES = ("person_name", "item_name")  # to read by; not looked at when the file comes in
MAX_ROWS = 5000
_WORDS = {
    LimitPost.MATE: ("মেট",),
    LimitPost.KEYMAN: ("কি-ম্যান", "কীম্যান", "কিম্যান"),
    LimitPost.WAYMAN: ("ওয়েম্যান", "ও\u09dfেম্যান"),  # a keyboard writes the second letter in two ways
    LimitPost.OTHER: ("অন্যান্য",),
}
POST_WORDS = {word: post for post, words in _WORDS.items() for word in words}


def _text(value: Any) -> str:
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # Excel turns a code or number of digits into a float
    return "" if value is None else str(value).strip()


def export_xlsx(organization: Organization) -> bytes:
    """Every limit, those for all stores first (their store is left empty)."""
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.title = "limits"
    sheet.append([*HEAD, *NAMES])
    for row in selectors_limits.limits(organization, every=True):
        person, item = row.employee, row.item
        sheet.append([
            row.office.key if row.office else "", row.post,
            (person.mobile or person.employee_no or "") if person else "",
            item.code if item else "", row.pool.code if row.pool else "", row.per_issue, row.per_month,
            person.name_bn if person else "", item.name_bn if item else "",
        ])  # fmt: skip
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _table(content: bytes) -> list[tuple[int, dict[str, str]]]:
    try:
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        sheet = book.active
        assert sheet is not None
        table = list(islice(sheet.iter_rows(values_only=True), MAX_ROWS + 2))
    except Exception:
        raise _invalid(
            "file", "This is not an Excel (.xlsx) file.", "এটি Excel (.xlsx) ফাইল নয়।", "bad_file"
        ) from None
    head = [_text(c).lower() for c in (table[0] if table else ())][: len(HEAD)]
    if head != list(HEAD):
        raise _invalid(
            "file", "The columns are not those of the template.", "কলামগুলো টেমপ্লেটের মতো নয়।", "bad_columns"
        )
    rows = [
        (number, {name: _text(cell) for name, cell in zip(HEAD, row, strict=False)})
        for number, row in enumerate(table[1:], start=2)
        if any(_text(c) for c in row[: len(HEAD)])
    ]
    if len(rows) > MAX_ROWS:
        raise _invalid("file", "Too many rows.", "অনেক বেশি সারি।", "too_many")
    return rows


class _Wrong(Exception):
    """One cell of a row that cannot be used: the column."""


def _read(organization: Organization, cells: dict[str, str]) -> tuple[Office | None, dict[str, Any]]:
    """The store and the data of one row, for `services_limits.save_limit`."""
    office = None
    if cells.get("store"):
        office = Office.objects.filter(organization=organization, key__iexact=cells["store"]).first()
        if office is None or office.warehouse_id is None:
            raise _Wrong("store")
    data: dict[str, Any] = {}
    post, person = cells.get("post", ""), cells.get("person_mobile", "")
    if bool(post) == bool(person):
        raise _Wrong("post_or_person")
    if post:
        data["post"] = str(POST_WORDS.get(post, post.upper()))
        if data["post"] not in LimitPost.values:
            raise _Wrong("post")
    else:
        people = Employee.objects.filter(organization=organization, is_active=True)
        mobile = normalise_mobile(person) or normalise_mobile(f"0{person}")  # Excel drops the first 0 of a number
        found = people.filter(mobile=mobile).first() if mobile else None
        found = found or people.filter(employee_no=person).first()
        if found is None:
            raise _Wrong("person_mobile")
        data["employee"] = found.pk
    code, category = cells.get("item_code", ""), cells.get("category", "")
    if bool(code) == bool(category):
        raise _Wrong("item_or_category")
    if code:
        item = Item.objects.filter(organization=organization, code__iexact=code).first()
        if item is None:
            raise _Wrong("item_code")
        data["item"] = item.pk
    else:
        pool = StockPool.objects.for_org(organization).filter(code__iexact=category, is_active=True).first()
        if pool is None:
            raise _Wrong("category")
        data["pool"] = pool.pk
    for field in ("per_issue", "per_month"):
        try:
            data[field] = services_limits._number(field, cells.get(field, "").replace(",", ""))
        except ValidationFailed:
            raise _Wrong(field) from None
    if data["per_issue"] is None and data["per_month"] is None:
        raise _Wrong("no_number")
    return office, data


def import_xlsx(actor: User, organization: Organization, content: bytes, *, save: bool = True) -> dict[str, Any]:
    """`{rows, errors: [{row, column}], changes: [{row, store, ..., was, action}], created, changed, same, saved}`"""
    rows = _table(content)
    errors: list[dict[str, Any]] = []
    todo: list[tuple[Office | None, dict[str, Any], PostLimit | None]] = []
    changes: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    count = {"created": 0, "changed": 0, "same": 0}
    for number, cells in rows:
        try:
            office, data = _read(organization, cells)
            key = (office.pk if office else None, *(data.get(x) for x in ("post", "employee", "item", "pool")))
            if key in seen:
                raise _Wrong("twice")
        except _Wrong as wrong:
            errors.append({"row": number, "column": str(wrong)})
            continue
        seen.add(key)
        mine = services_limits.same_target(services_limits._target(organization, office, data))
        numbers = {f: data[f] for f in ("per_issue", "per_month")}
        was = {f: getattr(mine, f) for f in numbers} if mine else None
        action = "created" if was is None else "same" if was == numbers else "changed"
        count[action] += 1
        target = {k: cells.get(k, "") for k in HEAD[:5]}
        changes.append({"row": number, **target, **numbers, "was": was, "action": action})
        if action != "same":
            todo.append((office, data, mine))
    report = {"rows": len(rows), "errors": errors, "changes": changes, **count, "saved": False}
    if errors or not save or not rows:
        return report
    with transaction.atomic():
        for office, data, mine in todo:
            services_limits.save_limit(actor, organization, office, data, limit_id=mine.pk if mine else None)
    report["saved"] = True
    return report
