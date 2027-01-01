"""Scheduled jobs of br_reports (beat entries in config/settings/br.py)."""

from __future__ import annotations

import logging
from collections.abc import Callable

from celery import shared_task

from core.common.tasks import BaseTask

logger = logging.getLogger(__name__)


def _once_a_day(key: str, work: Callable[[], dict[str, int]]) -> dict[str, int]:
    """Beat wakes these jobs every hour. `work` runs once a day: in the Dhaka hour the master setting `key` names, or at
    any later hour of that day when it has not run yet (a missed hour is caught up, D-BR-067). The day counts as done
    only after `work` ended well, so a failure or a killed worker is tried again an hour later (14.4)."""
    from django.core.cache import cache
    from django.utils import timezone

    from apps.br_org import services as org_services
    from core.settings_registry import selectors as settings_selectors

    hour = int(settings_selectors.get(key, org=org_services.br_organization()))
    now = timezone.localtime()
    done, running = (f"br-job-{word}:{key}:{now.date().isoformat()}" for word in ("ran", "runs"))
    if now.hour < hour or cache.get(done) or not cache.add(running, 1, 50 * 60):
        return {"skipped": 1}
    try:
        result = work()
        cache.set(done, 1, 26 * 3600)
        return result
    finally:
        cache.delete(running)


@shared_task(base=BaseTask, name="br_reports.monthly_return_daily")
def monthly_return_daily(actor_id: str | None = None) -> dict[str, int]:
    """Once a day, in the hour `br.jobs.return_hour` (06:00): drafts, reminders, the due-date sweep."""
    from . import services

    def work() -> dict[str, int]:
        return {"drafted": services.draft_all(), "reminded": services.remind_all(), "flagged": services.sweep_due()}

    result = _once_a_day("br.jobs.return_hour", work)
    logger.info("monthly return jobs", extra=result)
    return result


@shared_task(base=BaseTask, name="br_reports.keep_return_files")
def keep_return_files(version_id: str = "", actor_id: str | None = None) -> dict[str, int]:
    """Make and store the PDF and Excel of a submitted return. Without an id: of every one that still misses them."""
    from . import services_versions
    from .models import ReturnVersion

    if not version_id:
        return {"kept": services_versions.keep_missing()}
    version = ReturnVersion.objects.filter(pk=version_id).first()
    if version is None:
        return {"kept": 0}
    services_versions.keep(version)
    return {"kept": 1}


@shared_task(base=BaseTask, name="br_reports.dispatch_scheduled")
def dispatch_scheduled(actor_id: str | None = None) -> dict[str, int]:
    """Once a day, in the hour `br.jobs.report_hour` (07:00): mail the scheduled reports due today (6.6)."""
    from . import services_schedule

    result = _once_a_day("br.jobs.report_hour", services_schedule.dispatch_due)
    logger.info("scheduled reports", extra=result)
    return result
