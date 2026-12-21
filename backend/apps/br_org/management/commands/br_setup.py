from typing import Any

from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.br_org import services


class Command(BaseCommand):
    help = (
        "Apply BR's defaults on top of Smart Inventory: the BR organization, terminology, module switches, the default "
        "theme and the permission registry. Idempotent. Run once on a fresh install. --dry-run shows what would change."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--dry-run", action="store_true", help="print the changes and roll them back")

    def handle(self, *args: Any, **options: Any) -> None:
        dry = options["dry_run"]
        try:
            with transaction.atomic():
                report = services.apply_br_defaults()
                if dry:
                    transaction.set_rollback(True)
        except ImproperlyConfigured as error:
            raise CommandError(str(error)) from error
        for line in services.describe(report):
            self.stdout.write(line)
        if dry:
            self.stdout.write("dry run: nothing was saved")
        if report.conflicts:
            self.stdout.write(self.style.WARNING("conflicts were left as the admin set them"))
