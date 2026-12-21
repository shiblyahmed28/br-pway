from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.br_org import services_hrm


class Command(BaseCommand):
    help = (
        "Load employees from a CSV file (UTF-8, header row). Columns: "
        + ", ".join(services_hrm.IMPORT_COLUMNS)
        + ". Required: name_bn, name_en, designation (a designation code, e.g. MATE), office (an office key, e.g. "
        "SSAE/WAY-CML). Optional: employee_no, gang (a gang number in that office), staff_type (OFFICER, OPERATOR, "
        "MATE, KEYMAN, WAYMAN, OTHER; default from the designation), mobile (01XXXXXXXXX), email. All rows are "
        "checked first: if any row has an error, nothing is saved and every error is listed with its line number. "
        "--dry-run checks without saving."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--file", required=True, help="path of the CSV file")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            with open(options["file"], encoding="utf-8") as handle:
                text = handle.read()
        except OSError as error:
            raise CommandError(f"Cannot read {options['file']}: {error}") from error
        try:
            from django.db import transaction

            with transaction.atomic():
                report = services_hrm.import_employees(text)
                if options["dry_run"] and report.ok:
                    transaction.set_rollback(True)
        except services_hrm.ImportFileError as error:
            raise CommandError(str(error)) from error
        if not report.ok:
            for row in report.errors:
                self.stderr.write(f"line {row.line}: {row.field or 'row'}: {row.message}")
            raise CommandError(f"{len(report.errors)} row(s) have errors. Nothing was saved.")
        self.stdout.write(f"employees: {report.created} {'would be ' if options['dry_run'] else ''}created")
