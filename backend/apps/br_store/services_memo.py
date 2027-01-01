"""br_store: the official memo numbers of a store (14.1; docs/WORKFLOW.md, "Memo number management";
docs/modules/memo_numbers.md).

The Admin gives each store a file number, one for all papers (`MAIN`) or one for a kind of paper. A paper gets that
number, a dot and an issue number: `give`, inside the transaction that posts the paper. The file number stays locked
until that transaction ends, so a rollback leaves no hole and two papers never share a number. Kinds that use the same
file number share its counter. The year is the year in Dhaka on the day the number is given."""

from __future__ import annotations

import re
import uuid
from datetime import date
from typing import Any
from zoneinfo import ZoneInfo

from django.db import connection, transaction
from django.utils import timezone

from apps.br_org import golive
from apps.br_org.models import Office, OfficeStatus
from core.accounts.models import User
from core.audit import services as audit
from core.common.digits import bangla_digits
from core.common.exceptions import NotFoundError, UnprocessableError, ValidationFailed
from core.organizations.models import Organization
from core.settings_registry.services import need_reason

from . import selectors_memo
from .models import MemoAssignment, MemoCounter, MemoEntry, MemoFile, MemoKind, MemoState

DHAKA = ZoneInfo("Asia/Dhaka")
# the parts in the order they are printed, with their length
_HEAD = (("ministry", 2), ("department", 2), ("area", 4), ("office", 3))
FORMATS: dict[int, tuple[tuple[str, int], ...]] = {
    18: (*_HEAD, ("subject", 2), ("serial", 3), ("year", 2)),
    22: (*_HEAD, ("branch", 3), ("subject", 2), ("serial", 4), ("year", 2)),
}
PAPER_KINDS = tuple(k for k in MemoKind if k != MemoKind.MAIN)
_LATIN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
MAX_NUMBER_LENGTH = 40


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def today() -> date:
    return timezone.now().astimezone(DHAKA).date()


# ---------------------------------------------------------------- the Admin sets a number
def compose(digits: int, parts: dict[str, Any]) -> str:
    """The file number made of its parts, in Latin digits. Every part has its exact length; Bangla digits are fine."""
    if digits not in FORMATS:
        raise _invalid("digits", "Choose 18 or 22 digits.", "১৮ অথবা ২২ অঙ্ক বেছে নিন।")
    out: list[str] = []
    wrong: list[dict[str, object]] = []
    for name, length in FORMATS[digits]:
        text = str(parts.get(name) or "").strip().translate(_LATIN)
        if not re.fullmatch(rf"[0-9]{{{length}}}", text):
            wrong.append({"field": f"parts.{name}", "code": "length", "message": f"Needs exactly {length} digits."})
        out.append(text)
    if wrong:
        raise ValidationFailed(
            "Some parts do not have the right number of digits.",
            message_bn="কিছু অংশে অঙ্কের সংখ্যা ঠিক নেই।",
            details=wrong,
        )
    return ".".join(out)


def _taken(office: Office) -> ValidationFailed:
    return _invalid(
        "parts",
        f"This memo number belongs to {office.name_en}.",
        f"এই স্মারক নম্বর {office.name_bn} এর।",
        "taken",
    )


def _checked(organization: Organization, office: Office, data: dict[str, Any]) -> tuple[str, str]:
    """The kind and the file number, when it may be saved."""
    kind, day = str(data["kind"]), data["valid_from"]
    if kind not in MemoKind.values:
        raise _invalid("kind", "Choose the kind of paper.", "কাগজের ধরন বেছে নিন।")
    text = compose(int(data["digits"]), data["parts"])
    owner = MemoFile.objects.filter(organization=organization, text=text).select_related("office").first()
    if owner is not None and owner.office_id != office.pk:
        raise _taken(owner.office)
    mine = MemoAssignment.objects.filter(office=office, kind=kind)
    if day < today() and mine.filter(valid_from__lte=today()).exists():
        raise _invalid(
            "valid_from",
            "A change starts today or later. Old papers keep their number.",
            "পরিবর্তন আজ বা পরের কোনো তারিখ থেকে শুরু হবে। পুরোনো কাগজের নম্বর বদলাবে না।",
            "in_the_past",
        )
    if mine.filter(valid_from=day).exists():
        raise _invalid(
            "valid_from",
            "A number that starts on this date is there already. Remove it first.",
            "এই তারিখ থেকে শুরু হওয়া একটি নম্বর আছে। আগে সেটি মুছুন।",
            "twice",
        )
    return kind, text


def preview(organization: Organization, office: Office, data: dict[str, Any]) -> dict[str, str]:
    """What the paper would print, or the refusal that saving would give. Nothing is saved."""
    _, text = _checked(organization, office, data)
    return {"text": text, "preview_bn": bangla_digits(f"{text}.1")}


@transaction.atomic
def save_number(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> MemoAssignment:
    """`{kind, digits, parts, valid_from, reason}`"""
    # one change of a store at a time
    office = Office.objects.select_for_update(no_key=True, of=("self",)).get(pk=office.pk)
    if office.warehouse_id is None:
        raise NotFoundError()
    reason = need_reason(str(data.get("reason", "")))
    before = selectors_memo.in_force(office, str(data["kind"]), data["valid_from"])
    kind, text = _checked(organization, office, data)
    file, _ = MemoFile.objects.get_or_create(
        organization=organization, text=text,
        defaults={"office": office, "digits": int(data["digits"]), "created_by": actor, "updated_by": actor},
    )  # fmt: skip
    if file.office_id != office.pk:  # another store took it at this very moment
        raise _taken(file.office)
    row = MemoAssignment.objects.create(
        organization=organization, office=office, kind=kind, file=file, valid_from=data["valid_from"], reason=reason,
        created_by=actor, updated_by=actor,
    )  # fmt: skip
    audit.record(
        actor, "br_store.memo.set", row,
        {"number": [before.text if before else "", text], "after": {
            "office": office.key, "kind": kind, "valid_from": row.valid_from.isoformat(), "reason": reason}},
        organization=organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
    return row


@transaction.atomic
def remove_number(actor: User, organization: Organization, pk: uuid.UUID, reason: str) -> None:
    """Take back a number that has not started, or that no paper carries yet (a typing mistake)."""
    row = MemoAssignment.objects.filter(organization=organization, pk=pk).first()
    if row is None:
        raise NotFoundError()
    office = Office.objects.select_for_update(no_key=True, of=("self",)).get(pk=row.office_id)
    row = MemoAssignment.objects.select_related("file").filter(pk=pk).first()
    if row is None:
        raise NotFoundError()
    why = need_reason(reason)
    file = MemoFile.objects.select_for_update().get(pk=row.file_id)  # `give` locks this row too
    if row.valid_from <= today() and file.entries.exists():
        raise _invalid(
            "number",
            "Papers already carry this number. Set a new one with a later date.",
            "এই নম্বরে কাগজ হয়ে গেছে। পরের কোনো তারিখ থেকে নতুন নম্বর দিন।",
            "in_use",
        )
    changes = {"number": [file.text, ""], "after": {
        "office": office.key, "kind": row.kind, "valid_from": row.valid_from.isoformat(), "reason": why}}  # fmt: skip
    audit.record(
        actor, "br_store.memo.removed", row, changes, organization=organization, org_unit_id=office.org_unit_id
    )
    row.delete()
    if office.status == OfficeStatus.LIVE and not is_set(office):
        raise _invalid(
            "number",
            "A live store always needs a memo number. Set the new one first.",
            "চালু স্টোরের স্মারক নম্বর থাকতেই হবে। আগে নতুনটি দিন।",
            "last_one",
        )
    if not file.assignments.exists() and not file.entries.exists():
        file.delete()  # never printed: another store may have it


# ---------------------------------------------------------------- a paper gets its number
def give(
    office: Office, kind: MemoKind, paper: tuple[str, uuid.UUID], receiver: tuple[str, str], *, actor: User | None
) -> MemoEntry:
    """The next number for a paper of this kind. `paper`: its type and id; `receiver`: the name in Bangla and English.
    Call it before the stock rows are locked, always in the transaction that writes the paper."""
    if not connection.in_atomic_block:
        raise RuntimeError("give() must be called inside transaction.atomic() of the paper that uses the number")
    day = today()
    found = selectors_memo.in_force(office, kind, day)
    # papers under one file number take turns from here to the end of their transaction
    file = MemoFile.objects.select_for_update(no_key=True).filter(pk=found.pk).first() if found else None
    if file is None:
        raise UnprocessableError(
            f"{office.name_en} has no memo number. The Admin sets it in Store settings.",
            message_bn=f"{office.name_bn} এর স্মারক নম্বর দেওয়া নেই। অ্যাডমিন স্টোর সেটিংসে নম্বর দেবেন।",
            code="no_memo_number",
        )
    counter, _ = MemoCounter.objects.get_or_create(
        file=file, year=day.year, defaults={"organization_id": office.organization_id}
    )
    counter.last += 1
    counter.save(update_fields=["last"])
    return MemoEntry.objects.create(
        organization_id=office.organization_id, office=office, file=file, year=day.year, seq=counter.last,
        number=f"{file.text}.{counter.last}", kind=kind, given_on=day, receiver_bn=receiver[0][:200],
        receiver_en=receiver[1][:200], paper_type=paper[0], paper_id=paper[1], created_by=actor, updated_by=actor,
    )  # fmt: skip


def same_number(office: Office, one: MemoKind, other: MemoKind) -> bool:
    """Both kinds of paper stand under one file number today."""
    return selectors_memo.in_force(office, one, today()) == selectors_memo.in_force(office, other, today())


def new_paper_id() -> uuid.UUID:
    """The id of a paper that is written after its number was given."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT uuidv7()")
        return uuid.UUID(str(cursor.fetchone()[0]))


def cancel(actor: User | None, paper_type: str, paper_id: uuid.UUID, reason: str) -> int:
    """The paper no longer counts: its numbers stay in the register as cancelled and are not given again."""
    rows = list(
        MemoEntry.objects.select_for_update(of=("self",))
        .select_related("office", "organization")
        .filter(paper_type=paper_type, paper_id=paper_id, state=MemoState.GIVEN)
    )
    for row in rows:
        row.state, row.cancelled_at, row.cancel_reason = MemoState.CANCELLED, timezone.now(), reason[:300]
        row.updated_by = actor
        row.save()
        audit.record(
            actor, "br_store.memo.cancelled", row, {"after": {"number": row.number, "reason": row.cancel_reason}},
            organization=row.organization, org_unit_id=row.office.org_unit_id,
        )  # fmt: skip
    return len(rows)


# ---------------------------------------------------------------- going live
def is_set(office: Office) -> bool:
    """Every kind of paper has a number today."""
    return all(selectors_memo.in_force(office, kind, today()) for kind in PAPER_KINDS)


def register() -> None:
    golive.register_check(golive.Check("memo_number", "The memo number is set", "স্মারক নম্বর দেওয়া আছে", is_set))
