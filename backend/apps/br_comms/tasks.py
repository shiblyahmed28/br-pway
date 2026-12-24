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


@shared_task(base=BaseTask, bind=True, name="br_comms.deliver_notification", max_retries=2)
def deliver_notification(self, delivery_id: str, actor_id: str | None = None) -> None:  # type: ignore[no-untyped-def,unused-ignore]
    """Send one e-mail or SMS delivery; back off 30 s, 60 s between the three tries (`notify.services.MAX_ATTEMPTS`)."""
    from .notify import services

    if services.attempt(delivery_id):
        raise self.retry(countdown=30 * 2**self.request.retries)


@shared_task(base=BaseTask, name="br_comms.requeue_notifications")
def requeue_notifications(actor_id: str | None = None) -> int:
    """Pick up notifications that were left PENDING (beat: every 5 minutes)."""
    from .notify import services

    return services.requeue_overdue()


@shared_task(base=BaseTask, name="br_comms.purge_notification_bodies")
def purge_notification_bodies(actor_id: str | None = None) -> int:
    """Drop the text of old notifications (beat: nightly; the age is the setting `br.notify.body_retention_days`)."""
    from .notify import services

    return services.purge_old_bodies()
