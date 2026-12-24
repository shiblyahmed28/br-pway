"""Scheduled jobs of br_items (beat entry in config/settings/br.py)."""

from __future__ import annotations

import logging

from celery import shared_task

from core.common.tasks import BaseTask

logger = logging.getLogger(__name__)


@shared_task(base=BaseTask, name="br_items.recheck_reorder")
def recheck_reorder(actor_id: str | None = None) -> int:
    """Every morning: look again at each stock line with a level, so a crossing a failed handler missed is sent."""
    from . import services

    sent = services.recheck_all()
    logger.info("reorder re-check", extra={"sent": sent})
    return sent
