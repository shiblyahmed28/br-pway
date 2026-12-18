"""Reads of the imports app. Every query starts from the organization (invariant 11)."""

from __future__ import annotations

from django.db.models import QuerySet

from core.organizations.models import Organization

from .models import ImportJob, ImportJobRow


def jobs(organization: Organization) -> QuerySet[ImportJob]:
    return ImportJob.objects.for_org(organization).select_related("created_by")


def rows(job: ImportJob, outcome: str | None = None) -> QuerySet[ImportJobRow]:
    found = ImportJobRow.objects.filter(job=job)
    return found.filter(outcome=outcome) if outcome else found
