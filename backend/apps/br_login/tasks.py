"""Background jobs of br_login."""

from __future__ import annotations

from celery import shared_task

from core.common.tasks import BaseTask


@shared_task(base=BaseTask, name="br_login.send_code")
def send_code_task(ticket_id: str, channel: str = "", actor_id: str | None = None) -> None:
    """Send the code of a ticket. The code is made here, so it never travels through the queue."""
    from .services import send_code

    send_code(ticket_id, channel)


@shared_task(base=BaseTask, name="br_login.purge")
def purge(actor_id: str | None = None) -> int:
    from . import services

    return services.purge()
