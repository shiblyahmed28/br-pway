from __future__ import annotations

from typing import Any

from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _seed_defaults(sender: Any, **kwargs: Any) -> None:
    from .notify.services import seed_default_matrix

    seed_default_matrix()


class BrCommsConfig(AppConfig):
    name = "apps.br_comms"
    label = "br_comms"
    verbose_name = "BR: E-mail, SMS, OTP and notifications"

    def ready(self) -> None:
        from core.common import events

        from .notify import bridge
        from .notify.events import register_all

        register_all()
        bridge.connect(events)
        post_migrate.connect(_seed_defaults, sender=self, dispatch_uid="br_comms_default_matrix")
