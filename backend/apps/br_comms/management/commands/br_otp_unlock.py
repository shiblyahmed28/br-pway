"""`manage.py br_otp_unlock <username>`: open an account locked by failed codes when no administrator can do it."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.br_comms import otp
from core.accounts.models import User


class Command(BaseCommand):
    help = (
        "Unlock a user who was locked by three failed OTP challenges (for example when every administrator is locked)."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("username")

    def handle(self, *args: Any, **options: Any) -> None:
        user = User.objects.filter(username=options["username"]).first()
        if user is None:
            raise CommandError(f"No user named {options['username']}.")
        opened = otp.unlock(user, actor=None)
        self.stdout.write(self.style.SUCCESS("unlocked") if opened else "the account was not locked")
