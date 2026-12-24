"""Item master from Excel with the BR columns (D-BR-058): allowed pools, group, unit, gauge, section and the default
reorder level. All or nothing: any wrong row stops the whole file and the report names each one. Items are made through
`services_master.create_item`, so the similar-name rule and the audit rows are the same as on the screen."""

from __future__ import annotations

import io
from decimal import Decimal, InvalidOperation
from itertools import islice
from typing import Any

from django.db import transaction
from openpyxl import Workbook, load_workbook

from apps.inventory.models import StockPool
from apps.masterdata.models import UOM
from core.accounts.models import User
from core.common.exceptions import ValidationFailed
from core.organizations.models import Organization

from . import services, services_master
from .cleanup import normalize
from .services import _invalid

HEAD = ("name_bn", "name_en", "unit", "group", "pools", "gauge", "rail_section", "reorder_level", "sanction_scale")
OLD_HEAD = HEAD[:-1]  # files made from the first template have no sanction column: still accepted (D-BR-071)
MAX_ROWS = 2000
DEFAULT_POOL = "IMP"  # D-BR-058: a row that names no pool is Imprest stock


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def template_xlsx() -> bytes:
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.title = "items"
    sheet.append(list(HEAD))
    sheet.append(["ফিস প্লেট", "Fish plate", "NOS", "MISC", "IMP;CON", "NA", "", 50, 500])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def import_xlsx(actor: User, organization: Organization, content: bytes, *, save: bool = True) -> dict[str, Any]:
    try:
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        sheet = book.active
        assert sheet is not None
        table = list(islice(sheet.iter_rows(values_only=True), MAX_ROWS + 2))
    except Exception:
        raise _invalid(
            "file", "This is not an Excel (.xlsx) file.", "এটি Excel (.xlsx) ফাইল নয়।", "bad_file"
        ) from None
    head = [_text(c).lower() for c in (table[0] if table else ())]
    while head and not head[-1]:
        head.pop()
    if not table or head not in (list(HEAD), list(OLD_HEAD)):
        raise _invalid(
            "file", "The columns are not those of the template.", "কলামগুলো টেমপ্লেটের মতো নয়।", "bad_columns"
        )
    body = [(n, r) for n, r in enumerate(table[1:], start=2) if any(c not in (None, "") for c in r)]
    if len(body) > MAX_ROWS:
        raise _invalid("file", "Too many rows.", "অনেক বেশি সারি।", "too_many")
    pools = set(StockPool.objects.for_org(organization).filter(is_active=True).values_list("code", flat=True))
    units = set(UOM.objects.for_org(organization).filter(is_active=True).values_list("code", flat=True))
    groups = {g[0] for g in normalize.GROUPS_BY_CODE}
    errors: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    names: set[str] = set()
    for number, r in body:
        cells = list(r) + [None] * (len(HEAD) - len(r))
        name, unit, group = _text(cells[0]), _text(cells[2]).upper() or "NOS", _text(cells[3]).upper() or "MISC"
        pool_codes = [p.strip().upper() for p in _text(cells[4]).replace(",", ";").split(";") if p.strip()] or [
            DEFAULT_POOL
        ]
        level_raw, sanction_raw = _text(cells[7]), _text(cells[8])
        problem = ""
        if not name:
            problem = "name_bn"
        elif name in names:
            problem = "duplicate"
        elif unit not in units:
            problem = "unit"
        elif group not in groups:
            problem = "group"
        elif not set(pool_codes) <= pools:
            problem = "pools"
        level: Decimal | None = None
        if not problem and level_raw:
            try:
                level = Decimal(level_raw)
                if level < 0:
                    problem = "reorder_level"
            except InvalidOperation:
                problem = "reorder_level"
        sanction: Decimal | None = None
        if not problem and sanction_raw:
            try:
                sanction = Decimal(sanction_raw)
                if sanction < 0:
                    problem = "sanction_scale"
            except InvalidOperation:
                problem = "sanction_scale"
        if problem:
            errors.append({"row": number, "field": problem, "code": problem})
            continue
        names.add(name)
        rows.append({"data": {"name_bn": name, "name_en": _text(cells[1]), "unit_code": unit, "group_code": group,
                              "pool_codes": pool_codes, "gauge": _text(cells[5]).upper() or "NA",
                              "rail_section": _text(cells[6])},
                     "sanction": sanction, "level": level, "row": number})  # fmt: skip
    report: dict[str, Any] = {"rows": len(body), "errors": errors, "saved": False, "created": 0}
    if errors or not save or not rows:
        return report
    at = 0
    try:
        with transaction.atomic():  # one wrong name (an existing item) undoes the whole file
            for x in rows:
                at = x["row"]
                item = services_master.create_item(actor, organization, x["data"])
                if x["sanction"] is not None:
                    services.save_profile(actor, organization, item.pk, {"sanction_scale_default": x["sanction"]})
                if x["level"] is not None:
                    for code in x["data"]["pool_codes"]:
                        pool = StockPool.objects.for_org(organization).get(code=code)
                        services.save_reorder_level(actor, organization, item.pk, pool.pk, None, x["level"])
    except ValidationFailed as error:
        code = next((d.get("code", "invalid") for d in (error.details or [])), "invalid")
        report["errors"] = [{"row": at, "field": "name_bn", "code": code}]
        return report
    report.update(saved=True, created=len(rows))
    return report
