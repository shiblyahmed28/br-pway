# ruff: noqa: E501
"""br_store: damage write-off with approval, and the move of stock between pools (4.6).

Both papers hold one or more items (13.7). Damage: the report blocks the stock at once (a core status change AVAILABLE to DAMAGED, so nobody can issue it) and
goes to the approvers of the rule book (`rulebook.py`, `damage`: the AEN/SAEN). Approval posts the write-off (a core
adjustment out of DAMAGED); a rejection releases the stock again. Sent back, the stock stays blocked and the writer
corrects the report and sends it again.

Pool move: out of one pool, into another, in one core POOL_MOVE document with one challan number (series `br.challan`).
The AEN/SAEN approves it (`category_move`); until then the stock is held. Sent back, the writer corrects it.
All stock changes go through core's draft and posting services."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, replace
from typing import Any

from django.db import transaction

from apps.br_comms.notify.services import emit
from apps.br_items.selectors import unit_words
from apps.br_org.models import Office
from apps.inventory.models import ItemPool, StockGrade, StockPool
from apps.inventory.services import reservations
from apps.inventory.services.documents import adjustment, drafts, pool_move, status_change
from apps.workflow import registry as workflow_registry
from apps.workflow.models import InstanceStatus
from apps.workflow.services import engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.digits import bangla_digits
from core.common.exceptions import InvalidState, NotFoundError, PermissionDeniedError
from core.files import owners
from core.files.models import Attachment
from core.organizations.models import Organization

from . import rulebook
from .models import BrDamage, DamageStage, MoveStage, PoolTransfer
from .services_out import (
    Line,
    _allocate,
    _invalid,
    _read_lines,
    _version,
    _wh,
    engine_challan,
)

DAMAGE_TYPE = "br_damage"
MOVE_TYPE = "br_pool_move"
DAMAGE_APPROVE = "br.damage.approve"
MOVE_APPROVE = "br.pool_move.approve"
DAMAGE_PERM = "br.store.damage"
MOVE_PERM = "br.store.pool_move"
PAPER_OWNER = "br_store.damage"  # photos of the damage; the id is that of the blocking document

BLOCK_KIND = replace(status_change.KIND, permission=DAMAGE_PERM, source_doc_type="br.damage_block")
WRITEOFF_KIND = replace(
    adjustment.KIND, permission=DAMAGE_PERM, source_doc_type="br.damage_writeoff", check_post=None, approval_type=""
)
MOVE_KIND = replace(pool_move.KIND, permission=MOVE_PERM, source_doc_type="br.pool_move")


def _record(actor: User | None, action: str, document: Any, organization: Organization, **after: Any) -> None:
    audit.record(actor, f"br_store.{action}", document, {"after": after} if after else {}, organization=organization)


def _statuses(organization: Organization) -> drafts.Statuses:
    return drafts.Statuses(organization)


def _store(organization: Organization, office: Office) -> None:
    if office.warehouse_id is None or office.organization_id != organization.pk:
        raise NotFoundError()


def _said(lines: list[Line]) -> list[str]:
    """For the audit log."""
    return [f"{x.item.code} {x.pool.code}/{x.grade.code} {x.qty.normalize():f}" for x in lines]


def _words(lines: list[Line]) -> dict[str, str]:
    """The first item and how many more, for the message to the approver."""
    first, more = lines[0], len(lines) - 1
    return {
        "item_name_bn": first.item.name_bn + (f" (আরও {bangla_digits(str(more))}টি আইটেম)" if more else ""),
        "item_name_en": (first.item.name_en or first.item.name_bn) + (f" (and {more} more)" if more else ""),
        "qty": str(first.qty), "uom": first.item.base_uom.code, **unit_words(first.item.base_uom),
    }  # fmt: skip


def _writers(info: BrDamage | PoolTransfer) -> frozenset[uuid.UUID]:
    document = info.document
    return rulebook.writers(document.created_by_id, document.updated_by_id, info.created_by_id, info.updated_by_id)


# ---------------------------------------------------------------- damage
def _damage_input(organization: Organization, office: Office, data: dict[str, Any]) -> tuple[list[Line], str]:
    """`{lines: [{item, pool, grade, qty}], reason}`, checked."""
    reason = str(data.get("reason", "")).strip()
    if not reason:
        raise _invalid("reason", "Say what damaged it.", "কী কারণে ক্ষতি তা লিখুন।", "required")
    return _read_lines(organization, office, list(data.get("lines") or [])), reason


def _block(actor: User, organization: Organization, office: Office, lines: list[Line], reason: str) -> Any:
    """AVAILABLE to DAMAGED in the places it lies: nobody can issue it any more."""
    statuses = _statuses(organization)
    document = drafts.create(
        BLOCK_KIND, actor, organization, _wh(office), {"reason_code": "DAMAGE", "remarks": reason[:500]},
        [
            drafts.DocumentLine(item_id=line.item.pk, qty=qty, location_id=place.pk, status_id=statuses.get(None, "AVAILABLE").pk,
                                to_status_id=statuses.get(None, "DAMAGED").pk, pool_id=line.pool.pk, grade_id=line.grade.pk)
            for line in lines
            for place, qty, _cost in _allocate(organization, office, line)
        ],
    )  # fmt: skip
    drafts.post(
        BLOCK_KIND, actor, organization, document.pk, _version(document.pk), f"br-damage-block-{document.pk.hex}"
    )
    return document


def _send_damage(actor: User, organization: Organization, info: BrDamage, lines: list[Line]) -> None:
    instance = rulebook.ask(
        actor, organization, "damage", info.office, info.document_id, written_by=_writers(info)
    )  # fmt: skip
    _record(actor, "damage.proposed", info.document, organization, lines=_said(lines))
    if instance is not None and instance.status == InstanceStatus.PENDING:
        emit("br.damage.submitted", office=info.office, actor=actor, ref=("br_store.damage", str(info.document_id)),
             context={"approver_user_ids": [str(u) for u in instance.waiting_on], "office": info.office.display_code, **_words(lines)})  # fmt: skip


@transaction.atomic
def propose_damage(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> BrDamage:
    """Block the quantity (AVAILABLE to DAMAGED) and send the report for approval. Nothing leaves stock yet."""
    _store(organization, office)
    lines, reason = _damage_input(organization, office, data)
    document = _block(actor, organization, office, lines, reason)
    info = BrDamage.objects.create(
        organization=organization,
        document=document,
        office=office,
        reason_bn=reason[:300],
        created_by=actor,
        updated_by=actor,
    )
    _send_damage(actor, organization, info, lines)
    return info


@transaction.atomic
def correct_damage(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> BrDamage:
    """The writer corrects a report that was sent back and sends it again. The stock blocked before is given back and
    the right quantity is blocked instead: the report gets a new blocking document, so a new id."""
    info = _damage(organization, pk, lock=True)
    _only_the_writer(actor, info)
    if info.stage != DamageStage.SENT_BACK:
        raise InvalidState()
    _release(actor, organization, info)
    lines, reason = _damage_input(organization, info.office, data)
    before = info.document_id
    info.document = _block(actor, organization, info.office, lines, reason)
    info.stage, info.reason_bn, info.note, info.updated_by = DamageStage.WAITING, reason[:300], "", actor
    info.save()
    photos = Attachment.objects.filter(organization=organization, owner_type=PAPER_OWNER, owner_id=before)
    photos.update(owner_id=info.document_id)  # the photos belong to the report, not to its first blocking
    _record(actor, "damage.corrected", info.document, organization, before=str(before), lines=_said(lines))
    _send_damage(actor, organization, info, lines)
    return info


def _damage(organization: Organization, pk: uuid.UUID, *, lock: bool = False) -> BrDamage:
    query = BrDamage.objects.filter(organization=organization, document_id=pk).select_related("document", "office")
    if lock:
        query = query.select_for_update(of=("self",))
    found = query.first()
    if found is None:
        raise NotFoundError()
    return found


def _damage_on_approved(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    info = _damage(organization, pk, lock=True)
    if info.stage != DamageStage.WAITING:
        return
    statuses = _statuses(organization)
    blocked = info.document.lines.order_by("line_no")
    owner = rulebook.posts_as(info.created_by, info.office, DAMAGE_PERM)
    write = drafts.create(
        WRITEOFF_KIND, owner, organization, info.document.warehouse_id, {"reason_code": "DAMAGE", "remarks": info.reason_bn},
        [
            drafts.DocumentLine(item_id=x.item_id, qty=x.qty, location_id=x.location_id, status_id=statuses.get(None, "DAMAGED").pk,
                                direction="OUT", pool_id=x.pool_id, grade_id=x.grade_id)
            for x in blocked
        ],
    )  # fmt: skip
    drafts.post(WRITEOFF_KIND, owner, organization, write.pk, _version(write.pk), f"br-damage-off-{pk.hex}")
    info.writeoff, info.stage, info.updated_by = write, DamageStage.WRITTEN_OFF, actor
    info.save()
    _record(actor, "damage.written_off", info.document, organization, comment=comment)


def _release(actor: Any, organization: Organization, info: BrDamage) -> None:
    """Give the blocked stock back (DAMAGED to AVAILABLE) in the same places."""
    statuses = _statuses(organization)
    owner = rulebook.posts_as(info.created_by, info.office, DAMAGE_PERM)
    back = drafts.create(
        BLOCK_KIND, owner, organization, info.document.warehouse_id, {"reason_code": "DAMAGE", "remarks": f"released: {info.reason_bn}"[:500]},
        [
            drafts.DocumentLine(item_id=x.item_id, qty=x.qty, location_id=x.location_id, status_id=statuses.get(None, "DAMAGED").pk,
                                to_status_id=statuses.get(None, "AVAILABLE").pk, pool_id=x.pool_id, grade_id=x.grade_id)
            for x in info.document.lines.order_by("line_no")
        ],
    )  # fmt: skip
    drafts.post(
        BLOCK_KIND, owner, organization, back.pk, _version(back.pk), f"br-damage-release-{info.document_id.hex}"
    )


def _damage_answered(stage: str, action: str) -> Any:
    def done(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
        info = _damage(organization, pk, lock=True)
        if info.stage != DamageStage.WAITING:
            return
        if stage == DamageStage.REJECTED:
            _release(actor, organization, info)
        info.stage, info.note, info.updated_by = stage, comment[:500], actor
        info.save()
        _record(actor, action, info.document, organization, comment=comment)

    return done


def _only_the_writer(actor: User, info: Any) -> None:
    """A report or a move is withdrawn by the person who wrote it (a super admin may too), not by any keeper."""
    if info.created_by_id and info.created_by_id != actor.pk and not actor.is_super_admin:
        raise PermissionDeniedError()


@transaction.atomic
def cancel_damage(actor: User, organization: Organization, pk: uuid.UUID) -> BrDamage:
    info = _damage(organization, pk, lock=True)
    _only_the_writer(actor, info)
    if info.stage not in (DamageStage.WAITING, DamageStage.SENT_BACK):
        raise InvalidState()
    engine.withdraw(actor, organization, DAMAGE_TYPE, pk)
    _release(actor, organization, info)
    info.stage, info.updated_by = DamageStage.CANCELLED, actor
    info.save()
    _record(actor, "damage.cancelled", info.document, organization)
    return info


# ---------------------------------------------------------------- pool move
def _allowed_pool(organization: Organization, item: Any, pool: StockPool, number: int) -> None:
    allowed = set(ItemPool.objects.filter(organization=organization, item=item).values_list("pool_id", flat=True))
    if allowed and pool.pk not in allowed:
        raise _invalid(
            f"lines[{number}].to_pool",
            "This item cannot be kept in that category.",
            "এই আইটেম ঐ ক্যাটাগরিতে রাখা যায় না।",
            "pool_not_allowed",
        )


@dataclass(frozen=True)
class MoveLine:
    line: Line
    to_pool: StockPool
    to_grade: StockGrade


def _move_input(organization: Organization, office: Office, data: dict[str, Any]) -> tuple[list[MoveLine], str]:
    """`{lines: [{item, grade, from_pool, to_pool, to_grade, qty}], reason}`, checked."""
    reason = str(data.get("reason", "")).strip()
    if not reason:
        raise _invalid("reason", "Say why the stock moves.", "কেন স্থানান্তর তা লিখুন।", "required")
    rows = list(data.get("lines") or [])
    lines = _read_lines(organization, office, [{**r, "pool": r.get("from_pool", "")} for r in rows])
    pools = {p.code: p for p in StockPool.objects.for_org(organization).filter(is_active=True)}
    grades = {g.code: g for g in StockGrade.objects.for_org(organization).filter(is_active=True)}
    out = []
    for number, (row, line) in enumerate(zip(rows, lines, strict=True)):
        # the condition may change too (S/H to U/S): `to_grade`, else it stays (D-BR-064)
        to_grade = grades.get(str(row.get("to_grade", "") or line.grade.code).upper())
        if to_grade is None:
            raise _invalid(
                f"lines[{number}].to_grade", "Choose a valid condition.", "সঠিক অবস্থা বেছে নিন।", "to_grade"
            )
        to_pool = pools.get(str(row.get("to_pool", "")).upper())
        if to_pool is None or (to_pool.pk == line.pool.pk and to_grade.pk == line.grade.pk):
            raise _invalid(
                f"lines[{number}].to_pool", "Choose a different category.", "ভিন্ন ক্যাটাগরি বেছে নিন।", "to_pool"
            )
        _allowed_pool(organization, line.item, to_pool, number)
        out.append(MoveLine(line, to_pool, to_grade))
    return out, reason


def _move_lines(organization: Organization, office: Office, moves: list[MoveLine]) -> list[drafts.DocumentLine]:
    return [
        drafts.DocumentLine(item_id=m.line.item.pk, qty=qty, location_id=place.pk, pool_id=m.line.pool.pk, grade_id=m.line.grade.pk, to_pool_id=m.to_pool.pk, to_grade_id=m.to_grade.pk)
        for m in moves
        for place, qty, _cost in _allocate(organization, office, m.line)
    ]  # fmt: skip


def _moved(moves: list[MoveLine]) -> list[str]:
    said = _said([m.line for m in moves])
    return [f"{what} -> {m.to_pool.code}/{m.to_grade.code}" for what, m in zip(said, moves, strict=True)]


def _send_move(actor: User, organization: Organization, info: PoolTransfer) -> PoolTransfer:
    """The stock is held and the AEN/SAEN is asked."""
    _hold_move(actor, organization, info.document)
    rulebook.ask(actor, organization, "category_move", info.office, info.document_id, written_by=_writers(info))
    return info


@transaction.atomic
def pool_move_stock(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> PoolTransfer:
    """Out of one category into another of this store. It waits for approval; the stock is held until then."""
    _store(organization, office)
    moves, reason = _move_input(organization, office, data)
    document = drafts.create(
        MOVE_KIND, actor, organization, _wh(office), {"remarks": reason[:500]}, _move_lines(organization, office, moves)
    )  # fmt: skip
    info = PoolTransfer.objects.create(
        organization=organization,
        document=document,
        office=office,
        stage=MoveStage.WAITING_INCHARGE,
        reason_bn=reason[:300],
        created_by=actor,
        updated_by=actor,
    )
    _record(actor, "pool_move.created", document, organization, lines=_moved(moves))
    return _send_move(actor, organization, info)


@transaction.atomic
def correct_move(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> PoolTransfer:
    """The writer corrects a move that was sent back and sends it again."""
    info = _move(organization, pk, lock=True)
    _only_the_writer(actor, info)
    if info.stage != MoveStage.SENT_BACK:
        raise InvalidState()
    _release_move(actor, organization, info.document)  # the new line is checked against all the free stock
    moves, reason = _move_input(organization, info.office, data)
    info.document = drafts.update(
        MOVE_KIND, actor, organization, pk, _version(pk), {"remarks": reason[:500]}, _move_lines(organization, info.office, moves)
    )  # fmt: skip
    info.stage, info.reason_bn, info.note, info.updated_by = MoveStage.WAITING_INCHARGE, reason[:300], "", actor
    info.save()
    _record(actor, "pool_move.corrected", info.document, organization, lines=_moved(moves))
    return _send_move(actor, organization, info)


HOLD_TYPE = "br.pool_move"


def _hold_move(actor: Any, organization: Organization, document: Any) -> None:
    """A move that waits for its approval keeps its stock back, like a direct out (BR rule 3)."""
    for line in document.lines.order_by("line_no"):
        hold = reservations.Hold(
            location_id=line.location_id,
            item_id=line.item_id,
            qty=line.qty,
            pool_id=line.pool_id,
            grade_id=line.grade_id,
        )
        reservations.reserve(
            actor,
            organization,
            [hold],
            source_doc_type=HOLD_TYPE,
            source_doc_id=document.pk,
            remarks=f"line:{line.line_no}",
        )


def _release_move(actor: Any, organization: Organization, document: Any) -> None:
    reservations.release_for(actor, organization, HOLD_TYPE, document.pk)


def _post_move(actor: Any, organization: Organization, info: PoolTransfer) -> PoolTransfer:
    _release_move(actor, organization, info.document)  # the hold ends; the posting takes the stock
    challan = engine_challan(organization, info.office)
    document = info.document
    document.reference_no = challan
    document.save(update_fields=["reference_no"])
    owner = rulebook.posts_as(info.created_by, info.office, MOVE_PERM)
    drafts.post(MOVE_KIND, owner, organization, document.pk, _version(document.pk), f"br-pool-move-{document.pk.hex}")
    info.challan_no, info.stage, info.updated_by = challan, MoveStage.POSTED, actor
    info.save()
    _record(actor, "pool_move.posted", document, organization, challan_no=challan)
    return info


def _move(organization: Organization, pk: uuid.UUID, *, lock: bool = False) -> PoolTransfer:
    query = PoolTransfer.objects.filter(organization=organization, document_id=pk).select_related("document", "office")
    if lock:
        query = query.select_for_update(of=("self",))
    found = query.first()
    if found is None:
        raise NotFoundError()
    return found


def _move_on_approved(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    info = _move(organization, pk, lock=True)
    if info.stage == MoveStage.WAITING_INCHARGE:
        _post_move(actor, organization, info)


def _move_answered(stage: str) -> Any:
    def done(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
        info = _move(organization, pk, lock=True)
        if info.stage != MoveStage.WAITING_INCHARGE:
            return
        if stage == MoveStage.REJECTED:
            _release_move(actor, organization, info.document)
            drafts.cancel_rejected(MOVE_KIND, actor, info.document)
        info.stage, info.note, info.updated_by = stage, comment[:500], actor
        info.save()
        _record(actor, f"pool_move.{stage.lower()}", info.document, organization, comment=comment)

    return done


@transaction.atomic
def cancel_move(actor: User, organization: Organization, pk: uuid.UUID) -> PoolTransfer:
    info = _move(organization, pk, lock=True)
    _only_the_writer(actor, info)
    if info.stage not in (MoveStage.WAITING_INCHARGE, MoveStage.SENT_BACK):
        raise InvalidState()
    engine.withdraw(actor, organization, MOVE_TYPE, pk)
    _release_move(actor, organization, info.document)
    drafts.cancel(MOVE_KIND, actor, organization, pk, _version(pk))
    info.stage, info.updated_by = MoveStage.CANCELLED, actor
    info.save()
    return info


# ---------------------------------------------------------------- approval wiring
def _load_for(model: Any, open_stage: str, title: str) -> Any:
    def load(organization: Organization, pk: uuid.UUID) -> workflow_registry.DocumentInfo | None:
        info = (
            model.objects.filter(organization=organization, document_id=pk)
            .select_for_update(of=("self",))
            .select_related("document", "office")
            .first()
        )
        if info is None:
            return None
        document = info.document
        return workflow_registry.DocumentInfo(
            number="", title=f"{title} {info.office.display_code}", version=document.version, open_for_approval=info.stage == open_stage,
            warehouse_id=document.warehouse_id, requester_id=info.created_by_id or document.created_by_id,
            authors=_writers(info),
        )  # fmt: skip

    return load


def _photo_owner(organization: Organization, pk: uuid.UUID) -> owners.OwnerRecord | None:
    info = BrDamage.objects.filter(organization=organization, document_id=pk).select_related("office").first()
    return owners.OwnerRecord(info, info.office.org_unit_id, info.office.warehouse_id) if info else None


def _photos_open(organization: Organization, pk: uuid.UUID) -> bool:
    """What an approver has answered does not get new photos."""
    return BrDamage.objects.filter(
        organization=organization, document_id=pk, stage__in=(DamageStage.WAITING, DamageStage.SENT_BACK)
    ).exists()


def register() -> None:
    owners.register(
        PAPER_OWNER, _photo_owner, view_permission=None, manage_permission=DAMAGE_PERM, is_open=_photos_open
    )
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=DAMAGE_TYPE, name_en="Damage write-off", name_bn="ক্ষতি বাতিল", approve_permission=DAMAGE_APPROVE, submit_permission=DAMAGE_PERM,
            load=_load_for(BrDamage, DamageStage.WAITING, "Damage"), on_approved=_damage_on_approved,
            on_rejected=_damage_answered(DamageStage.REJECTED, "damage.rejected"), on_returned=_damage_answered(DamageStage.SENT_BACK, "damage.sent_back"),
            link=lambda pk: f"/br/approvals?id={pk}", announces_outcome=False,
        )
    )  # fmt: skip
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=MOVE_TYPE, name_en="Category move", name_bn="ক্যাটাগরি স্থানান্তর", approve_permission=MOVE_APPROVE,
            submit_permission=MOVE_PERM, load=_load_for(PoolTransfer, MoveStage.WAITING_INCHARGE, "Category move"), on_approved=_move_on_approved,
            on_rejected=_move_answered(MoveStage.REJECTED), on_returned=_move_answered(MoveStage.SENT_BACK), link=lambda pk: f"/br/approvals?id={pk}",
            announces_outcome=False,
        )
    )  # fmt: skip
