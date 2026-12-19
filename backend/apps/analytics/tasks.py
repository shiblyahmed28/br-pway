from __future__ import annotations

from celery import shared_task

from core.common.tasks import BaseTask


@shared_task(base=BaseTask, name="analytics.run_report")
def run_report(execution_id: str, actor_id: str | None = None) -> str:
    from .services import reports

    return str(reports.run_queued(execution_id))
