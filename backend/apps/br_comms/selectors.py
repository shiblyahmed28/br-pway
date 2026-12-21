"""br_comms: read-only queries. Office scope comes from br_org.selectors once a model is office-bound (none yet:
the outboxes are system tables for the Admin and the demo)."""

from __future__ import annotations

from django.db.models import QuerySet

from .models import SmsOutbox


def sms_outbox() -> QuerySet[SmsOutbox]:
    return SmsOutbox.objects.all()
