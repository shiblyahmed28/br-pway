"""Scheduled jobs of br_reports (beat entries in config/settings/br.py)."""

from __future__ import annotations

import logging

from celery import shared_task

from core.common.tasks import BaseTask

logger = logging.getLogger(__name__)


@shared_task(base=BaseTask, name="br_reports.monthly_return_daily")
def monthly_return_daily(actor_id: str | None = None) -> dict[str, int]:
    """Every morning, 06:00 Dhaka: make the drafts that are due, send the reminders, flag what passed its due date."""
    from . import services

    result = {"drafted": services.draft_all(), "reminded": services.remind_all(), "flagged": services.sweep_due()}
    logger.info("monthly return jobs", extra=result)
    return result


@shared_task(base=BaseTask, name="br_reports.dispatch_scheduled")
def dispatch_scheduled(actor_id: str | None = None) -> dict[str, int]:
    """Every morning, 07:00 Dhaka: mail the scheduled reports that are due today (6.6)."""
    from . import services_schedule

    result = services_schedule.dispatch_due()
    logger.info("scheduled reports", extra=result)
    return result
