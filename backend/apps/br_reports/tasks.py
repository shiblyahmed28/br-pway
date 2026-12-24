"""Scheduled jobs of br_reports (beat entries in config/settings/br.py)."""

from __future__ import annotations

import logging

from celery import shared_task

from core.common.tasks import BaseTask

logger = logging.getLogger(__name__)


def _is_the_hour(key: str) -> bool:
    """Beat wakes these jobs every hour; the master setting `key` says which Dhaka hour does the work (D-BR-053)."""
    from django.utils import timezone

    from apps.br_org import services as org_services
    from core.settings_registry import selectors as settings_selectors

    hour = int(settings_selectors.get(key, org=org_services.br_organization()))
    return bool(timezone.localtime().hour == hour)


@shared_task(base=BaseTask, name="br_reports.monthly_return_daily")
def monthly_return_daily(actor_id: str | None = None) -> dict[str, int]:
    """Once a day, in the hour `br.jobs.return_hour` (06:00): drafts, reminders, the due-date sweep."""
    from . import services

    if not _is_the_hour("br.jobs.return_hour"):
        return {"skipped": 1}
    result = {"drafted": services.draft_all(), "reminded": services.remind_all(), "flagged": services.sweep_due()}
    logger.info("monthly return jobs", extra=result)
    return result


@shared_task(base=BaseTask, name="br_reports.dispatch_scheduled")
def dispatch_scheduled(actor_id: str | None = None) -> dict[str, int]:
    """Once a day, in the hour `br.jobs.report_hour` (07:00): mail the scheduled reports due today (6.6)."""
    from . import services_schedule

    if not _is_the_hour("br.jobs.report_hour"):
        return {"skipped": 1}
    result = services_schedule.dispatch_due()
    logger.info("scheduled reports", extra=result)
    return result
