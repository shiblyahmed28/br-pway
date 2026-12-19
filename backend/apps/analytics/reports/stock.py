"""The sample report that proves the engine: stock balance."""

from __future__ import annotations

from typing import Any

from apps.inventory import report_selectors

from .base import MONEY, QUANTITY, VALUE_VIEW, Column, Filter, ReportDefinition, ReportQuery
from .registry import register

VIEW_ONLY = ("view",)
ALL = ("view", "export_pdf", "export_xlsx", "export_csv")


def _stock_balance(query: ReportQuery) -> Any:
    return report_selectors.stock_balance(
        query.organization, query.warehouse_ids, query.filters, combined=query.combined
    )


register(
    ReportDefinition(
        code="stock_balance",
        en="Stock balance",
        bn="মজুত স্থিতি",
        rows=_stock_balance,
        columns=(
            Column("warehouse", "Warehouse", "গুদাম", source="warehouse_code", per_warehouse=True),
            Column(
                "warehouse_name", "Warehouse name", "গুদামের নাম", bilingual=True, default=False, per_warehouse=True
            ),
            Column("sku", "Item code", "পণ্যের কোড"),
            Column("item_name", "Item", "পণ্য", bilingual=True),
            Column("category", "Category", "শ্রেণি", source="category_name", bilingual=True, default=False),
            Column("unit", "Unit", "একক", source="unit_code"),
            Column("on_hand", "On hand", "হাতে আছে", QUANTITY, source="on_hand_sum"),
            Column("reserved", "Reserved", "সংরক্ষিত", QUANTITY, source="reserved_sum"),
            Column("available", "Available", "ব্যবহারযোগ্য", QUANTITY),
            Column("unit_cost", "Average cost", "গড় মূল্য", MONEY, default=False, permission=VALUE_VIEW),
            Column("value", "Value", "মোট মূল্য", MONEY, total=True, permission=VALUE_VIEW),
        ),
        filters=(
            Filter("category", "Category", "শ্রেণি", "category"),
            Filter("search", "Item code or name", "পণ্যের কোড বা নাম", "text"),
        ),
        default_access={
            "ORG_ADMIN": ALL,
            "STORE_INCHARGE": ALL,
            "SUPERVISOR": ALL,
            "MANAGEMENT": ALL,
            "AUDITOR": VIEW_ONLY,
            "STORE_KEEPER": VIEW_ONLY,
        },
    )
)
