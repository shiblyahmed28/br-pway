# ruff: noqa: E501
"""br_reports: the English wording of a report's rows, for the screen only.

The rows hold Bangla, because the printed papers are always Bangla (rule 10). For someone who reads the screen in
English every cell with a known English name gets a second value next to it: `<key>_en` (`office_name_bn` becomes
`office_name_en`). Free text that people typed stays as they typed it."""

from __future__ import annotations

from typing import Any

from apps.br_org.models import Employee, Office
from apps.br_store.models import WorkType
from core.organizations.models import Organization

from .bre1730 import TYPE_BN
from .labels import BN
from .ledger import CATEGORY_BN

SUBTOTAL_BN, GANG_BN = "উপমোট: ", "গ্যাং "
CATEGORY_EN = {
    "opening": "Opening", "purchase": "Purchase / receipt", "direct_in": "Direct stock in", "recovered": "Returned / recovered",
    "direct_out": "Direct stock out", "req_issue": "Requisition issue", "transfer_in": "Transfer in",
    "transfer_out": "Transfer out", "damage": "Damage / write-off", "audit_in": "Audit (surplus)", "audit_out": "Audit (shortage)",
    "adjust_in": "Adjustment (in)", "adjust_out": "Adjustment (out)", "pool_in": "Category change (in)",
    "pool_out": "Category change (out)", "other_in": "Other in", "other_out": "Other out",
}  # fmt: skip
FIXED = {
    "হ্যাঁ": "Yes", "না": "No", "মজুদ শেষ": "Out of stock", "রিঅর্ডারের নিচে": "Below reorder level",
    "অনুমোদনের অপেক্ষায়": "Waiting for approval", BN["WRITTEN_OFF"]: "Written off", BN["SHORTAGE"]: "Received, shortage",
    BN["RECEIVED"]: "Received", BN["AGAINST_PR"]: "Against purchase requisition", BN["PROJECT"]: "From a project",
    BN["CONTRACT"]: "From a contract", BN["SECTION_REHAB"]: "From section rehabilitation",
    BN["RECOVERED"]: "Recovered after work", BN["DIRECT"]: "Direct stock in", BN["RETURNED"]: "Sent back",
}  # fmt: skip


def _words(codes: dict[str, str]) -> dict[str, str]:
    return {bn: code.replace("_", " ").capitalize() for code, bn in codes.items()}


def _unique(pairs: Any) -> dict[str, str]:
    """Names with one English form; two people with the same Bangla name and different English names are left out."""
    seen: dict[str, set[str]] = {}
    for bn, en in pairs:
        if bn and en:
            seen.setdefault(bn, set()).add(en)
    return {bn: next(iter(ens)) for bn, ens in seen.items() if len(ens) == 1}


def with_english(organization: Organization, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from apps.masterdata.models import Item

    texts = {v for r in rows for v in r.values() if isinstance(v, str)}
    offices = _unique(Office.objects.filter(organization=organization).values_list("name_bn", "name_en"))
    known = {
        **_words(TYPE_BN), **_words(BN), **{CATEGORY_BN[k]: en for k, en in CATEGORY_EN.items()}, **FIXED,
        **_unique(WorkType.objects.filter(organization=organization).values_list("name_bn", "name_en")),
        **_unique(Employee.objects.filter(organization=organization, name_bn__in=texts).values_list("name_bn", "name_en")),
        **offices,
    }  # fmt: skip
    codes = {str(r["item_code"]) for r in rows if r.get("item_code")}
    items = dict(Item.objects.filter(organization=organization, code__in=codes).values_list("code", "name_en"))

    def english(key: str, value: str, row: dict[str, Any]) -> str | None:
        if key in ("item_name", "item_name_bn"):
            return items.get(str(row.get("item_code", ""))) or None
        if key == "path":
            head = "Subtotal: " if value.startswith(SUBTOTAL_BN) else ""
            return head + " / ".join(offices.get(x, x) for x in value.removeprefix(SUBTOTAL_BN).split(" / "))
        if value.startswith(GANG_BN):
            return f"Gang {value.removeprefix(GANG_BN)}"
        return known.get(value)

    out = []
    for row in rows:
        more = {
            f"{key.removesuffix('_bn')}_en": text
            for key, value in row.items()
            if isinstance(value, str) and value and (text := english(key, value, row))
        }
        out.append({**more, **row})
    return out
