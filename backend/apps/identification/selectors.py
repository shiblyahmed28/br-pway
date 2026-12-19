"""Reads of the identification app."""

from __future__ import annotations

import uuid

from django.db.models import QuerySet

from core.organizations.models import Organization

from .models import IdentificationPolicy, LabelPrintJob, LabelTemplate


def templates(organization: Organization) -> QuerySet[LabelTemplate]:
    return LabelTemplate.objects.for_org(organization).order_by("code")


def print_jobs(organization: Organization, printed_by: uuid.UUID | None = None) -> QuerySet[LabelPrintJob]:
    """The whole history, or one person's."""
    rows = LabelPrintJob.objects.for_org(organization).select_related("template", "created_by").order_by("-id")
    return rows if printed_by is None else rows.filter(created_by_id=printed_by)


def policies(organization: Organization) -> QuerySet[IdentificationPolicy]:
    return IdentificationPolicy.objects.for_org(organization).order_by("technology", "level", "id")
