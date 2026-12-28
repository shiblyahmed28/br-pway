"""`python manage.py list_login_numbers`: active people who cannot log in, because their mobile number is missing, not
valid, or used by somebody else too. Changes nothing; correct the numbers on the staff page."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand

from apps.br_login import selectors


class Command(BaseCommand):
    help = "List active people without a valid mobile number of their own (it is their login). Changes nothing."

    def handle(self, *args: Any, **options: Any) -> None:
        rows = selectors.people_without_number()
        for username, mobile, problem in rows:
            self.stdout.write(f"{username}\t{mobile or '-'}\t{problem}")
        self.stdout.write(f"{len(rows)} active people cannot log in." if rows else "Every active person has a number.")
