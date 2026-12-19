from __future__ import annotations

from celery import shared_task

from core.common.tasks import BaseTask

from .services import reservations


@shared_task(base=BaseTask, name="inventory.expire_reservations")
def expire_reservations() -> int:
    return reservations.expire_due()
