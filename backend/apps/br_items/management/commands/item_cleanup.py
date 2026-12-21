"""`manage.py item_cleanup --file docs/data/items-526-raw.tsv [--export docs/data/item-mapping.xlsx]`: build a draft
clean-up batch from the pilot item list and print its report. Nothing is imported until the batch is approved."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.br_items import services_cleanup as cleanup
from apps.br_org import services as org_services
from core.accounts.models import User


class Command(BaseCommand):
    help = "Build a draft item clean-up batch from the raw pilot list and print its report."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--file", required=True)
        parser.add_argument("--export", help="also write the mapping sheet (xlsx) to this path")

    def handle(self, *args: Any, **options: Any) -> None:
        path = Path(options["file"])
        if not path.exists():
            raise CommandError(f"No such file: {path}")
        actor = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
        if actor is None:
            raise CommandError("No super admin to act as: run core's `make seed` first.")
        organization = org_services.br_organization()
        batch = cleanup.build_batch(
            actor, organization, cleanup.parse_tsv(path.read_text(encoding="utf-8-sig")), path.name
        )
        for key, value in cleanup.report(batch).items():
            self.stdout.write(f"{key}: {value}")
        self.stdout.write(f"batch {batch.pk} (draft). Review and approve it in the clean-up screen or the API.")
        if options["export"]:
            Path(options["export"]).write_bytes(cleanup.export_mapping(batch))
            self.stdout.write(f"mapping sheet written to {options['export']}")
