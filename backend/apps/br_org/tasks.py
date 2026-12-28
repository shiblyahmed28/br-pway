"""Scheduled jobs of br_org (beat entry in config/settings/br.py)."""

from __future__ import annotations

import logging

from celery import shared_task

from core.common.tasks import BaseTask

logger = logging.getLogger(__name__)


@shared_task(base=BaseTask, name="br_org.follow_acting")
def follow_acting(actor_id: str | None = None) -> int:
    """Just after midnight: open approvals go to who acts from today, or back to who returned."""
    from . import services_acting

    moved = services_acting.follow_the_day()
    logger.info("acting persons", extra={"moved": moved})
    return moved
