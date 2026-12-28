# ruff: noqa: E501
"""br_store: damage write-off with approval, and the move of stock between pools (4.6).

Damage: the report blocks the stock at once (a core status change AVAILABLE to DAMAGED, so nobody can issue it) and
goes up the chain `br.chain.damage` (approval type `br_damage`, permission `br.damage.approve`). Approval posts the
write-off (a core adjustment out of DAMAGED); a rejection or a send back releases the stock again.

Pool move: out of one pool, into another, in one core POOL_MOVE document with one challan number (series `br.challan`).
The Store In-Charge approves first when the store's `POOL_MOVE` switch is on and the sender is not the In-Charge.
All stock changes go through core's draft and posting services."""

from __future__ import annotations

import uuid
from dataclasses import replace
from decimal import Decimal
from typing import Any

from django.db import transaction

from apps.br_comms.notify.services import emit
from apps.br_org import holders
from apps.br_org.models import Office
from apps.inventory.models import ItemPool, StockGrade, StockPool
from apps.inventory.services import reservations
from apps.inventory.services.documents import adjustment, drafts, pool_move, status_change
from apps.workflow import registry as workflow_registry
from apps.workflow.models import InstanceStatus
from apps.workflow.services import engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import InvalidState, NotFoundError, PermissionDeniedError, ValidationFailed
from core.organizations.models import Organization

from . import chains, policy
from .models import BrDamage, DamageStage, MoveStage, PoolTransfer
from .services_out import (
    Line,
    _allocate,
    _invalid,
    _quantity,
    _read_lines,
    _uuid,
    _version,
    _wh,
    engine_challan,
)

DAMAGE_TYPE = "br_damage"
MOVE_TYPE = "br_pool_move"
DAMAGE_APPROVE = "br.damage.approve"
INCHARGE_APPROVE = "br.store.approve"
DAMAGE_PERM = "br.store.damage"
MOVE_PERM = "br.store.pool_move"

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


def _one_line(organization: Organization, office: Office, item: Any, pool: str, grade: str, qty: Any) -> Line:
    return _read_lines(organization, office, [{"item": item, "pool": pool, "grade": grade, "qty": qty}])[0]


# ---------------------------------------------------------------- damage
@transaction.atomic
def propose_damage(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> BrDamage:
    """Block the quantity (AVAILABLE to DAMAGED) and send the report up the chain. Nothing leaves stock yet."""
    _store(organization, office)
    reason = str(data.get("reason", "")).strip()
    if not reason:
        raise _invalid("reason", "Say what damaged it.", "কী কারণে ক্ষতি তা লিখুন।", "required")
    line = _one_line(
        organization, office, data.get("item"), str(data.get("pool", "")), str(data.get("grade", "")), data.get("qty")
    )
    statuses = _statuses(organization)
    chunks = _allocate(organization, office, line)
    document = drafts.create(
        BLOCK_KIND, actor, organization, _wh(office), {"reason_code": "DAMAGE", "remarks": reason[:500]},
        [
            drafts.DocumentLine(item_id=line.item.pk, qty=qty, location_id=place.pk, status_id=statuses.get(None, "AVAILABLE").pk,
                                to_status_id=statuses.get(None, "DAMAGED").pk, pool_id=line.pool.pk, grade_id=line.grade.pk)
            for place, qty, _cost in chunks
        ],
    )  # fmt: skip
    drafts.post(
        BLOCK_KIND, actor, organization, document.pk, _version(document.pk), f"br-damage-block-{document.pk.hex}"
    )
    info = BrDamage.objects.create(
        organization=organization,
        document=document,
        office=office,
        reason_bn=reason[:300],
        created_by=actor,
        updated_by=actor,
    )
    own = holders.is_in_charge(actor, organization, office)
    chain = policy.chain_for("damage", office, by_incharge=own)
    if own:
        _record(actor, "damage.incharge_step_skipped", document, organization)
    if not chain:  # the In-Charge was the only step
        _record(actor, "damage.proposed", document, organization, qty=str(line.qty), item=line.item.code)
        _damage_on_approved(actor, organization, document.pk, "")
        info.refresh_from_db()
        return info
    chains.ensure_workflow(actor, organization, DAMAGE_TYPE, office, chain, "ক্ষতি বাতিল")
    instance = engine.submit(actor, organization, DAMAGE_TYPE, document.pk)
    _record(actor, "damage.proposed", document, organization, qty=str(line.qty), item=line.item.code)
    if instance.status == InstanceStatus.PENDING:
        emit("br.damage.submitted", office=office, actor=actor, ref=("br_store.damage", str(document.pk)),
             context={"approver_user_ids": [str(u) for u in instance.waiting_on], "office": office.display_code, "item_name_bn": line.item.name_bn,
                      "item_name_en": line.item.name_en or line.item.name_bn, "qty": str(line.qty), "uom": line.item.base_uom.code})  # fmt: skip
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
    owner = info.created_by or actor  # the approver needs no stock right: the keeper's own report is written off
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
    owner = info.created_by or actor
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


def _damage_closed(stage: str, action: str) -> Any:
    def done(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
        info = _damage(organization, pk, lock=True)
        if info.stage != DamageStage.WAITING:
            return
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
    if info.stage != DamageStage.WAITING:
        raise InvalidState()
    engine.withdraw(actor, organization, DAMAGE_TYPE, pk)
    _release(actor, organization, info)
    info.stage, info.updated_by = DamageStage.CANCELLED, actor
    info.save()
    _record(actor, "damage.cancelled", info.document, organization)
    return info


# ---------------------------------------------------------------- pool move
def _allowed_pool(organization: Organization, item: Any, pool: StockPool) -> None:
    allowed = set(ItemPool.objects.filter(organization=organization, item=item).values_list("pool_id", flat=True))
    if allowed and pool.pk not in allowed:
        raise _invalid(
            "to_pool",
            "This item cannot be kept in that category.",
            "এই আইটেম ঐ ক্যাটাগরিতে রাখা যায় না।",
            "pool_not_allowed",
        )


def move_needs_incharge(actor: User, organization: Organization, office: Office) -> bool:
    return policy.incharge_required(office, "pool_move") and not holders.is_in_charge(actor, organization, office)


@transaction.atomic
def pool_move_stock(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> PoolTransfer:
    """`{item, grade, from_pool, to_pool, qty, reason}`: out of one pool into another of this store. Posts at once, or
    waits for the Store In-Charge when the store's `POOL_MOVE` switch is on."""
    _store(organization, office)
    reason = str(data.get("reason", "")).strip()
    if not reason:
        raise _invalid("reason", "Say why the stock moves.", "কেন স্থানান্তর তা লিখুন।", "required")
    line = _one_line(
        organization,
        office,
        data.get("item"),
        str(data.get("from_pool", "")),
        str(data.get("grade", "")),
        data.get("qty"),
    )
    to_pool = (
        StockPool.objects.for_org(organization)
        .filter(code=str(data.get("to_pool", "")).upper(), is_active=True)
        .first()
    )
    to_grade = line.grade  # the grade may change too (S/H to U/S): `to_grade`, else it stays (D-BR-064)
    wanted = str(data.get("to_grade", "") or "").upper()
    if wanted and wanted != line.grade.code:
        chosen = StockGrade.objects.for_org(organization).filter(code=wanted, is_active=True).first()
        if chosen is None:
            raise _invalid("to_grade", "Choose a valid condition.", "সঠিক অবস্থা বেছে নিন।", "to_grade")
        to_grade = chosen
    if to_pool is None or (to_pool.pk == line.pool.pk and to_grade.pk == line.grade.pk):
        raise _invalid("to_pool", "Choose a different category.", "ভিন্ন ক্যাটাগরি বেছে নিন।", "to_pool")
    _allowed_pool(organization, line.item, to_pool)
    chunks = _allocate(organization, office, line)
    document = drafts.create(
        MOVE_KIND, actor, organization, _wh(office), {"remarks": reason[:500]},
        [
            drafts.DocumentLine(item_id=line.item.pk, qty=qty, location_id=place.pk, pool_id=line.pool.pk, grade_id=line.grade.pk, to_pool_id=to_pool.pk, to_grade_id=to_grade.pk)
            for place, qty, _cost in chunks
        ],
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
    _record(actor, "pool_move.created", document, organization, qty=str(line.qty), to=to_pool.code)
    if move_needs_incharge(actor, organization, office):
        chains.ensure_workflow(actor, organization, MOVE_TYPE, office, [policy.INCHARGE], "ক্যাটাগরি স্থানান্তর")
        engine.submit(actor, organization, MOVE_TYPE, document.pk)
        _hold_move(actor, organization, document)
        return info
    return _post_move(actor, organization, info)


HOLD_TYPE = "br.pool_move"


def _hold_move(actor: Any, organization: Organization, document: Any) -> None:
    """A move that waits for the In-Charge keeps its stock back, like a direct out (BR rule 3)."""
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
    drafts.post(MOVE_KIND, actor, organization, document.pk, _version(document.pk), f"br-pool-move-{document.pk.hex}")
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


def _move_closed(stage: str) -> Any:
    def done(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
        info = _move(organization, pk, lock=True)
        if info.stage != MoveStage.WAITING_INCHARGE:
            return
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
    if info.stage != MoveStage.WAITING_INCHARGE:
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
            warehouse_id=document.warehouse_id, requester_id=document.created_by_id,
            authors=frozenset({document.created_by_id} if document.created_by_id else ()),
        )  # fmt: skip

    return load


def register() -> None:
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=DAMAGE_TYPE, name_en="Damage write-off", name_bn="ক্ষতি বাতিল", approve_permission=DAMAGE_APPROVE, submit_permission=DAMAGE_PERM,
            load=_load_for(BrDamage, DamageStage.WAITING, "Damage"), on_approved=_damage_on_approved,
            on_rejected=_damage_closed(DamageStage.REJECTED, "damage.rejected"), on_returned=_damage_closed(DamageStage.REJECTED, "damage.sent_back"),
            link=lambda pk: f"/br/approvals?id={pk}", announces_outcome=False,
        )
    )  # fmt: skip
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=MOVE_TYPE, name_en="Category move: Store In-Charge", name_bn="ক্যাটাগরি স্থানান্তর: স্টোর ইনচার্জ", approve_permission=INCHARGE_APPROVE,
            submit_permission=MOVE_PERM, load=_load_for(PoolTransfer, MoveStage.WAITING_INCHARGE, "Category move"), on_approved=_move_on_approved,
            on_rejected=_move_closed(MoveStage.REJECTED), on_returned=_move_closed(MoveStage.REJECTED), link=lambda pk: f"/br/approvals?id={pk}",
            announces_outcome=False,
        )
    )  # fmt: skip


_ = (Decimal, ValidationFailed, StockGrade, _quantity, _uuid)
