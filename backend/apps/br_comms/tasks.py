"""Scheduled jobs of br_comms."""

from __future__ import annotations

import logging

from celery import shared_task

from core.common.tasks import BaseTask

logger = logging.getLogger(__name__)


@shared_task(base=BaseTask, name="br_comms.send_queued_emails")
def send_queued_emails(actor_id: str | None = None) -> int:
    """Send the mails that waited for a free day under the cap (beat: every morning)."""
    from .services import send_queued

    sent = send_queued()
    logger.info("queued e-mails sent", extra={"count": sent})
    return sent
