"""`manage.py export_clean_items [--batch ID | --file raw.tsv] --out fixtures/items_clean.json`: write the clean item
list the seed step imports. From an approved batch (`--batch`), or from the rules alone (`--file`: the suggestion,
marked `approved: false`, for the demo until BR has checked the mapping)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.br_items import selectors
from apps.br_items import services_cleanup as cleanup
from apps.br_org import services as org_services


class Command(BaseCommand):
    help = "Write the clean item list (fixture) from an approved batch or from the raw file."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--batch")
        parser.add_argument("--file")
        parser.add_argument("--out", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        if bool(options["batch"]) == bool(options["file"]):
            raise CommandError("Give exactly one of --batch and --file.")
        if options["batch"]:
            batch = selectors.batch_of(org_services.br_organization(), options["batch"])
            if batch is None:
                raise CommandError("No such batch.")
            data = cleanup.fixture_from_batch(batch)
        else:
            path = Path(options["file"])
            data = cleanup.fixture_from_rows(cleanup.parse_tsv(path.read_text(encoding="utf-8-sig")), path.name)
        Path(options["out"]).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        self.stdout.write(f"{len(data['items'])} items written to {options['out']} (approved: {data['approved']})")
