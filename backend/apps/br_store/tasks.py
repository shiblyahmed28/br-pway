"""Scheduled jobs of br_store."""

from __future__ import annotations

import logging

from celery import shared_task

from core.common.tasks import BaseTask

logger = logging.getLogger(__name__)


@shared_task(base=BaseTask, name="br_store.remind_recovery")
def remind_recovery(actor_id: str | None = None) -> int:
    """Remind the store keepers about recovered material that has not come back (beat: every morning)."""
    from .services_in import remind_recovery as run

    sent = run()
    logger.info("recovery reminders sent", extra={"count": sent})
    return sent


@shared_task(base=BaseTask, name="br_store.send_daily_out")
def send_daily_out(actor_id: str | None = None) -> int:
    """Yesterday's stock out for the AEN and SAEN (beat: every morning)."""
    from .services_daily import send_daily_list

    sent = send_daily_list()
    logger.info("daily stock out lists sent", extra={"count": sent})
    return sent


@shared_task(base=BaseTask, name="br_store.remind_and_escalate")
def remind_and_escalate(actor_id: str | None = None) -> dict[str, int]:
    """Remind approvers and let the DEN in on papers that wait too long (beat: every hour). Safe to run twice."""
    from .services_waiting import remind_and_escalate as run

    return run()
