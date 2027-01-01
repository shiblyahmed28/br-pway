"""`make sms-check [to=01…]`: are the SMS keys right? With a number it sends one real SMS, else nothing."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.br_comms import services
from apps.br_comms.adapters import NotConfigured
from apps.br_comms.adapters.sms import get_sms_adapter
from apps.br_comms.adapters.sms.cloudxino import CloudXinoSmsAdapter, GatewayError
from core.common.exceptions import ValidationFailed

TEXT = "BR P-Way MMS: test message. If you can read it, SMS works."


class Command(BaseCommand):
    help = "Check the SMS keys: balance and approved sender ids. With --to it also sends one real SMS."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--to", default="", help="Mobile number that gets one real test SMS")

    def handle(self, *args: Any, **options: Any) -> None:
        adapter = get_sms_adapter()
        if adapter.name == "mock":
            raise CommandError("No real SMS: SMS_PROVIDER=mock. Set SMS_PROVIDER=cloudxino and its keys in .env.")
        if missing := adapter.missing():
            raise CommandError(f"No real SMS: {', '.join(missing)} not set in .env.")
        try:
            if isinstance(adapter, CloudXinoSmsAdapter):
                for path in ("/balance", "/sender-ids"):
                    self.stdout.write(f"{path[1:]}: {adapter.call('GET', path)}")
            if not options["to"]:
                self.stdout.write("The keys work. Nothing was sent; to send one real SMS: make sms-check to=01…")
                return
            result = services.send_sms(options["to"], TEXT, urgent=True)
        except ValidationFailed as error:
            raise CommandError(str(error)) from None
        except (NotConfigured, GatewayError, OSError) as error:
            raise CommandError(f"{adapter.name}: {error}") from None
        if result.status != "SENT":
            raise CommandError(f"not sent: {result.error}")
        self.stdout.write(self.style.SUCCESS(f"One SMS sent by {result.provider} ({result.parts} part)."))
