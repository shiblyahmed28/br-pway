"""`make mail-test TO=x@y`: send one test e-mail in the current EMAIL_MODE and say what happened."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.br_comms import services
from apps.br_comms.models import EmailStatus


class Command(BaseCommand):
    help = "Send a test e-mail in the current EMAIL_MODE (mailpit or gmail)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--to", required=True, help="Recipient address")

    def handle(self, *args: Any, **options: Any) -> None:
        row = services.send_email(
            options["to"],
            "BR P-Way MMS: test e-mail",
            "This is a test message from BR P-Way MMS. If you can read it, e-mail delivery works.\n"
            "বিআর পি-ওয়ে এমএমএস থেকে পরীক্ষামূলক বার্তা।",
        )
        if row.status == EmailStatus.SENT:
            self.stdout.write(self.style.SUCCESS(f"sent in {row.mode} mode to {row.to}"))
        elif row.status == EmailStatus.QUEUED:
            self.stdout.write(self.style.WARNING(f"daily cap reached: queued for {row.send_on}"))
        else:
            raise CommandError(f"not sent: {row.error}")
