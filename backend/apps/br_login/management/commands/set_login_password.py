"""`python manage.py set_login_password --username <u> [--mobile <number>]`: the first password of the Admin.

The password is typed twice at the prompt and never given as an argument: arguments stay in the shell's history and
in the list of running programs."""

from __future__ import annotations

from getpass import getpass
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.br_login import services
from core.accounts.models import User
from core.common.exceptions import ApiError


class Command(BaseCommand):
    help = "Set the website password of a person, typed at the prompt (for the first Admin)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--username", required=True)
        parser.add_argument("--mobile", default="", help="login number, for a person without a staff record")

    def handle(self, *args: Any, **options: Any) -> None:
        user = User.objects.filter(username=options["username"], is_active=True).first()
        if user is None:
            raise CommandError("No active person has this user name.")
        password = getpass("New password: ")
        if password != getpass("The same password again: "):
            raise CommandError("The two passwords differ. Nothing was changed.")
        try:
            services.set_password_by_command(user, password, options["mobile"])
        except ApiError as error:
            raise CommandError(error.message) from None
        self.stdout.write(f"The password of {user.username} is set.")
