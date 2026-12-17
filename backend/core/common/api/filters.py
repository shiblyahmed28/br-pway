"""Whitelisted filtering: `?field=`, `?field__in=a,b` for fields a view lists in `filter_fields`.

Anything not listed is ignored (never turned into an ORM lookup), so clients cannot probe arbitrary columns.
"""

from typing import Any

from django.db.models import QuerySet
from rest_framework.filters import BaseFilterBackend
from rest_framework.request import Request


class WhitelistFilterBackend(BaseFilterBackend):
    def filter_queryset(self, request: Request, queryset: QuerySet[Any], view: Any) -> QuerySet[Any]:
        allowed: tuple[str, ...] = tuple(getattr(view, "filter_fields", ()))
        filters: dict[str, Any] = {}
        for param in request.query_params:
            raw = request.query_params.get(param, "")
            field, _, lookup = param.partition("__")
            if field not in allowed or lookup not in ("", "in"):
                continue
            if lookup == "in":
                filters[param] = [part for part in raw.split(",") if part != ""]
            else:
                filters[field] = raw
        return queryset.filter(**filters) if filters else queryset

    def get_schema_operation_parameters(self, view: Any) -> list[dict[str, Any]]:
        return [
            {"name": name, "in": "query", "required": False, "schema": {"type": "string"}}
            for name in getattr(view, "filter_fields", ())
        ]
