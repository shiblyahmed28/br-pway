"""Every report the system can run. 8.3 ships one; the pack is 8.5."""

from __future__ import annotations

from .base import ReportDefinition

REPORTS: dict[str, ReportDefinition] = {}


def register(*definitions: ReportDefinition) -> None:
    for definition in definitions:
        REPORTS[definition.code] = definition
