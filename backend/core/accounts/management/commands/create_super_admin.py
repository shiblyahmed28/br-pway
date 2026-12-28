"""`python manage.py create_super_admin --email <e> --username <u>`: bootstrap the first Super Admin.

Makes the user only. `set_login_password` then gives them a mobile number and a password, typed at the prompt.
"""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from core.accounts import services
from core.common.exceptions import ApiError


class Command(BaseCommand):
    help = "Create the first Super Admin. Give them a password with set_login_password afterwards."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--email", required=True, help="e-mail address of the person (given by the human)")
        parser.add_argument("--username", required=True)
        parser.add_argument("--name", default="", help="display name (default: the username)")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            user = services.create_super_admin(options["username"], options["email"], options["name"])
        except ApiError as exc:
            detail = f" ({exc.details[0]['field']})" if exc.details else ""
            raise CommandError(f"{exc.message}{detail}") from None
        self.stdout.write(f"Super admin '{user.username}' created ({user.email}).")
        self.stdout.write(
            f"Next: python manage.py set_login_password --username {user.username} --mobile <mobile number>"
        )
