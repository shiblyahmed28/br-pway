from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.br_org.role_sync import sync_roles


class Command(BaseCommand):
    help = (
        "Add the permissions the role templates give but existing roles lack (run after an update). Roles an admin "
        "customized are left alone. --prune also removes permissions a template no longer gives. --dry-run saves nothing."  # noqa: E501
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--prune", action="store_true")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        with transaction.atomic():
            report = sync_roles(prune=options["prune"])
            if options["dry_run"]:
                transaction.set_rollback(True)
        self.stdout.write(
            f"templates changed {report.templates_changed}, roles changed {report.roles_changed}, "
            f"permissions added {report.added}, removed {report.removed}"
        )
        if report.customized:
            self.stdout.write(
                f"customized, left alone: {len(report.customized)} ({', '.join(report.customized[:5])}...)"
            )
        if report.unknown:
            self.stdout.write(self.style.WARNING(f"not in the permission registry: {', '.join(report.unknown)}"))
        if options["dry_run"]:
            self.stdout.write("dry run: nothing was saved")
