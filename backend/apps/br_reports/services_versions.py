"""br_reports: every submit of a monthly return is kept with its PDF and Excel (14.4).

The row is written with the submit. The two files take up to a minute for a busy store, so they are made afterwards: by
the worker, by the first mail or person that needs them, or at the latest when the DEN opens the month again. Until then
the month is locked, so they show what was submitted. Once made they are never made again."""

from __future__ import annotations

import hashlib
import logging
import uuid
from collections.abc import Callable
from typing import Any

from django.db import transaction
from django.utils import timezone

from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.files.selectors import storage

from . import bre1730, bre_render
from .models import SENT, MonthlyReturn, ReturnVersion

logger = logging.getLogger(__name__)
KINDS = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def create(ret: MonthlyReturn, event_id: uuid.UUID | None) -> ReturnVersion:
    """The version of a return that was just submitted; the worker makes its files after the commit."""
    version = ReturnVersion.objects.create(
        organization=ret.organization, monthly_return=ret, number=ret.reopen_count + 1,
        checked_by=ret.checked_by, checked_at=ret.checked_at, submitted_by=ret.submitted_by,
        submitted_at=ret.submitted_at, memo_no=ret.memo_no, was_late=ret.was_late, sent_to=ret.sent_to,
        event_id=event_id, created_by=ret.submitted_by, updated_by=ret.submitted_by,
    )  # fmt: skip
    if event_id is not None:  # a demo seed tells nobody; its files are made when somebody opens them
        transaction.on_commit(lambda: _queue(version.pk))
    return version


def _queue(pk: uuid.UUID) -> None:
    from .tasks import keep_return_files

    keep_return_files.delay(str(pk))


def keep(version: ReturnVersion) -> ReturnVersion:
    """Make and store the files of this version, once. Whoever comes second waits and finds them."""
    if version.stored_at is not None:
        return version
    with transaction.atomic():
        row = ReturnVersion.objects.select_for_update(of=("self",)).get(pk=version.pk)
        if row.stored_at is not None:
            return row
        ret = MonthlyReturn.objects.select_related("office").get(pk=row.monthly_return_id)
        if ret.status not in SENT or row.number != ret.reopen_count + 1:
            raise NotFoundError()  # the month is open again: its figures are no longer what was sent
        data = bre1730.build_return(ret.office, ret.year, ret.month)
        made: list[str] = []
        try:
            row.pdf_file, row.pdf_sha256 = _save(row, "pdf", bre_render.pdf(data), made)
            row.xlsx_file, row.xlsx_sha256 = _save(row, "xlsx", bre_render.xlsx(data), made)
            row.stored_at = timezone.now()
            row.save()
        except BaseException:
            for key in made:
                storage().delete(key)  # no row points at it
            raise
    return row


def _save(version: ReturnVersion, fmt: str, body: bytes, made: list[str]) -> tuple[str, str]:
    key = f"{version.organization_id}/returns/{version.monthly_return_id}/{version.number}-{uuid.uuid4().hex}.{fmt}"
    storage().save(key, body)
    made.append(key)
    return key, hashlib.sha256(body).hexdigest()


def file(version: ReturnVersion, fmt: str) -> tuple[str, bytes]:
    """Name and bytes of the PDF or Excel of this version, exactly as it was sent."""
    row = keep(version)
    ret = row.monthly_return
    try:
        with storage().open(row.pdf_file if fmt == "pdf" else row.xlsx_file) as handle:
            body = handle.read()
    except FileNotFoundError:
        logger.error("a kept monthly return is not in the storage", extra={"version": str(row.pk)})
        raise NotFoundError() from None
    again = f"-v{row.number}" if row.number > 1 else ""
    return f"BRE1730-{ret.office.display_code}-{ret.year}-{ret.month:02d}{again}.{fmt}", body


def close(ret: MonthlyReturn, actor: User | None) -> None:
    """The month is about to be opened again: keep what was sent, and note who opened it and why."""
    version = ret.versions.filter(number=ret.reopen_count + 1).first()
    if version is None:
        return
    version = keep(version)
    version.reopened_by, version.reopened_at, version.reopen_reason = actor, timezone.now(), ret.reopen_reason
    version.save(update_fields=["reopened_by", "reopened_at", "reopen_reason", "updated_at"])


def paper(ret: MonthlyReturn, fmt: str, *, pool: str = "", number: int | None = None) -> tuple[str, bytes]:
    """The file a person asks for: a kept version by its number, the whole return of a submitted month as it was sent,
    else what the ledger says now (an open month, or one category for the screen)."""
    kept = ret.versions.all()
    if number is not None:
        if (version := kept.filter(number=number).first()) is None:
            raise NotFoundError("Unknown version.")
        return file(version, fmt)
    if ret.status in SENT and not pool and (version := kept.filter(number=ret.reopen_count + 1).first()) is not None:
        return file(version, fmt)
    data = bre1730.build_return(ret.office, ret.year, ret.month)
    draw: Callable[[], bytes] = (lambda: bre_render.xlsx(data)) if fmt == "xlsx" else lambda: bre_render.pdf(data, pool)
    return bre_render.file_name(data, fmt), draw()


def keep_missing(limit: int = 20) -> int:
    """Make the files that are still missing (the worker stood still, or the queue was lost). Run every hour."""
    rows: Any = ReturnVersion.objects.filter(stored_at__isnull=True, monthly_return__status__in=SENT)
    made = 0
    for version in rows.order_by("-submitted_at")[:limit]:
        try:
            keep(version)
            made += 1
        except Exception:  # one store must not hold up the others; the next hour tries again
            logger.exception("a monthly return could not be kept", extra={"version": str(version.pk)})
    return made
