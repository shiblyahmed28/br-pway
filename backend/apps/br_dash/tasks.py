"""Scheduled jobs of br_dash (beat entry in config/settings/br.py)."""

from __future__ import annotations

import logging

from celery import shared_task

from core.common.tasks import BaseTask

logger = logging.getLogger(__name__)


@shared_task(base=BaseTask, name="br_dash.snapshot_nightly")
def snapshot_nightly(actor_id: str | None = None) -> dict[str, int]:
    """Every night, 01:00 Dhaka: yesterday's snapshot of every store (the trend charts read these)."""
    from . import services

    result = {"stores": services.snapshot_all()}
    logger.info("dashboard snapshots", extra=result)
    return result
