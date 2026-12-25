from typing import Any

from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.br_org import seeding, services
from core.accounts.models import User

# The seed steps that hold no demo data: what a real installation starts from (D-BR-106).
STRUCTURE = (
    "levels", "role_templates", "item_masters", "work_types", "requisition_delegation", "organogram", "office_roles",
    "designations", "admin_role",
)  # fmt: skip


class Command(BaseCommand):
    help = (
        "Apply BR's defaults on top of Smart Inventory: the BR organization, terminology, module switches, the default "
        "theme and the permission registry. Idempotent. Run once on a fresh install. --dry-run shows what would "
        "change. --structure also makes the office levels, the organogram with its stores and roles, designations, "
        "work types, units and item groups, without any demo person, item or stock (a real install)."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--dry-run", action="store_true", help="print the changes and roll them back")
        parser.add_argument("--structure", action="store_true", help="also make the offices, roles and master data")

    def handle(self, *args: Any, **options: Any) -> None:
        dry = options["dry_run"]
        if options["structure"]:
            if dry:
                raise CommandError("--structure cannot be tried with --dry-run.")
            if (
                not User.objects.filter(is_super_admin=True, is_active=True)
                .exclude(keycloak_sub=services.SYSTEM_SUB)
                .exists()
            ):
                raise CommandError("Make the first administrator before: python manage.py create_super_admin")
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
        if options["structure"]:
            for name in STRUCTURE:
                for result in seeding.run(name):
                    self.stdout.write(f"{result.name}: created {result.created}, already there {result.existing}")
