"""Core's `inventory.posted` event → the below-reorder check (once per crossing, see services.check_reorder)."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from . import services

logger = logging.getLogger(__name__)


def on_posted(*, transaction_id: uuid.UUID, **_: Any) -> None:
    services.check_after_posting(transaction_id)


def connect(events: Any) -> None:
    events.subscribe("inventory.posted", on_posted)
