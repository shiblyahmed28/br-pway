"""`make push-check to=<user name or mobile number>`: send one push to the phones of a person and say what happened."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.br_comms import devices
from apps.br_comms.adapters import NotConfigured
from apps.br_comms.adapters.push import get_push_adapter
from apps.br_comms.notify.push_text import TITLE
from apps.br_org.models import Employee
from apps.br_org.phone import normalise_mobile
from core.accounts.models import User


def _person(text: str) -> User | None:
    user = User.objects.filter(username=text, is_active=True).first()
    if user is None and (mobile := normalise_mobile(text)):
        employee = Employee.objects.filter(mobile=mobile, user__is_active=True).select_related("user").first()
        user = employee.user if employee else None
    return user


class Command(BaseCommand):
    help = "Send one real push to the phones of a person."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--to", default="", help="User name or mobile number of a person with the app")

    def handle(self, *args: Any, **options: Any) -> None:
        adapter = get_push_adapter()
        if adapter.name == "mock":
            raise CommandError("No real push: PUSH_PROVIDER=mock. Set PUSH_PROVIDER=fcm and its file in .env.")
        if adapter.missing():
            raise CommandError("No real push: FCM_SERVICE_ACCOUNT_FILE in .env names no readable service account file.")
        if not options["to"]:
            raise CommandError("Who gets it? make push-check to=<user name or mobile number>")
        person = _person(options["to"])
        if person is None:
            raise CommandError("No active person has this user name or mobile number.")
        try:
            went = devices.send(person.pk, TITLE["en"], "Test message. Push works.", {})
        except NotConfigured as error:
            raise CommandError(str(error)) from None
        if not went.phones:
            raise CommandError("This person has no phone with the app. They must log in to the app first.")
        if not went.sent:
            raise CommandError(f"not sent: {went.error}")
        self.stdout.write(self.style.SUCCESS(f"Push sent to {went.sent} of {went.phones} phone(s)."))
