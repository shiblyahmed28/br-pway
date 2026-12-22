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
