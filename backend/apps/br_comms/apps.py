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

        from . import schema  # noqa: F401  (registers the API schema extension)
        from .notify import bridge
        from .notify.events import register_all

        register_all()
        bridge.connect(events)
        from django.db.models.signals import post_save, pre_save

        post_save.connect(_revoke_on_deactivation, sender="accounts.User", dispatch_uid="br_comms_revoke_on_off")
        pre_save.connect(
            _skip_placeholder_mail,
            sender="notifications.NotificationDelivery",
            dispatch_uid="br_comms_skip_placeholder",
        )
        post_migrate.connect(_seed_defaults, sender=self, dispatch_uid="br_comms_default_matrix")


def _revoke_on_deactivation(sender, instance, created, **kwargs) -> None:
    """A person who is switched off loses every verified sign-in session at once (audit 2)."""
    if not created and not instance.is_active:
        from . import otp

        otp.revoke_sessions(instance)


def _skip_placeholder_mail(sender, instance, **kwargs) -> None:
    """Core mails the address of the login. A person with only a mobile number has a made-up one there (D-BR-018):
    such a mail can only bounce, so it is not sent. BR's own message reaches them by SMS or their real address."""
    from core.notifications.models import DeliveryStatus

    if instance.status == DeliveryStatus.QUEUED and instance.event_type == "approval.requested":
        # BR tells every approver itself, in their language and with a link that works (D-BR-091)
        instance.status = DeliveryStatus.SKIPPED
        instance.error = "br_sends_this"
        return

    from .otp import PLACEHOLDER_DOMAIN

    if instance.status == DeliveryStatus.QUEUED and instance.recipient.lower().endswith(PLACEHOLDER_DOMAIN):
        instance.status = DeliveryStatus.SKIPPED
        instance.error = "no_real_address"
