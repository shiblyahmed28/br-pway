"""br_store: limits per post and per person (docs/WORKFLOW.md, "How limits work"; docs/modules/br_store.md, "Limits").

`check_lines` is the only place that decides whether a line is above its limit. Requisitions, direct stock out, the
screens and the phone all ask it. It uses the first limit it finds, in this order, and at each place the store's own
value before the one for every store:

1. the person's own limit for the item, then for the stock category
2. the limit of the person's post for the item
3. the limit of the person's post for the stock category

No limit found: the SSAE decides alone. Who approves a line above it is in `rulebook.above_limit`."""

from __future__ import annotations

import uuid
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction

from apps.br_org import selectors as org_selectors
from apps.br_org.models import Employee, Office
from apps.inventory.models import StockPool
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Item
from apps.workflow import registry as workflow_registry
from apps.workflow.models import ApprovalInstance, RequisitionState
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import NotFoundError, PermissionDeniedError, ValidationFailed
from core.common.lengths import parse_ft_in
from core.organizations.models import Organization

from . import rulebook, selectors_limits
from .models import BrReqInfo, LimitPost, PostLimit
from .selectors_limits import Drawn
from .services_dates import counts_on

CREATE, ISSUE, OUT = "workflow.requisition.create", "workflow.requisition.issue", "br.store.issue"
ZERO = Decimal(0)
MAX_QTY = Decimal(10) ** 11  # DECIMAL(14,3)
FAR_ABOVE = Decimal(10) ** 6  # how many times a limit of 0 any quantity is


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


# ---------------------------------------------------------------- the check
@dataclass(frozen=True)
class Ask:
    """One line of a paper. `pool` None: a requisition does not name the category."""

    item: uuid.UUID
    qty: Decimal
    pool: uuid.UUID | None = None


@dataclass(frozen=True)
class Check:
    """What `check_lines` says about one line. Lines under the same limit are judged together: `asked` is their sum.
    `left` is what may still be drawn now without the AEN/SAEN (None: no limit)."""

    line: Ask
    rule: PostLimit | None
    asked: Decimal
    used: Decimal
    left: Decimal | None
    why: tuple[str, ...]  # "issue", "month" or both; empty: within
    times: Decimal  # the larger of the two amounts, as a multiple of its limit

    @property
    def over(self) -> bool:
        return bool(self.why)

    def shown(self) -> dict[str, Any]:
        rule = self.rule
        return {
            "item": str(self.line.item), "pool": str(self.line.pool) if self.line.pool else None,
            "qty": self.line.qty, "asked": self.asked, "used": self.used, "left": self.left, "over": self.over,
            "why": list(self.why),
            "rule": None if rule is None else {
                "id": str(rule.pk), "by": "person" if rule.employee_id else "post", "post": rule.post,
                "of": "item" if rule.item_id else "category", "every_store": rule.office_id is None,
                "per_issue": rule.per_issue, "per_month": rule.per_month,
            },
        }  # fmt: skip


def _rank(row: PostLimit) -> tuple[bool, bool, bool]:
    """Lower comes first: person before post, item before category, the store's own value before the general one."""
    return (row.employee_id is None, row.item_id is None, row.office_id is None)


def _strictness(row: PostLimit) -> tuple[Decimal, Decimal]:
    return (
        MAX_QTY if row.per_issue is None else row.per_issue,
        MAX_QTY if row.per_month is None else row.per_month,
    )


def _find(rows: list[PostLimit], item: uuid.UUID, pools: Collection[uuid.UUID]) -> PostLimit | None:
    """The first limit for an item that is, or may be, in one of these categories. When a requisition leaves several
    categories open and more than one has a limit, the strictest of them counts."""
    fitting = [r for r in rows if r.item_id == item or r.pool_id in pools]
    if not fitting:
        return None
    kind = min(_rank(r) for r in fitting)[:2]
    best: dict[Any, PostLimit] = {}
    for row in sorted((r for r in fitting if _rank(r)[:2] == kind), key=_rank):
        best.setdefault(row.pool_id, row)
    return min(best.values(), key=_strictness)


def _times(amount: Decimal, limit: Decimal | None) -> Decimal:
    if limit is None or amount <= 0:
        return ZERO
    return FAR_ABOVE if limit == 0 else min(amount / limit, FAR_ABOVE)


def lock_store(office: Office) -> None:
    """From here to the end of the transaction no other paper can promise stock of this store: stock outs and transfer
    orders all take it, before they look at what is free."""
    Office.objects.select_for_update(no_key=True, of=("self",)).filter(pk=office.pk).first()


def lock_person(office: Office, person: Employee | None) -> None:
    """From here to the end of the transaction no other paper can draw on the same monthly limit, or on the stock of the
    store. Taken before any stock is locked, always the person first, so that two papers never wait for each other."""
    if person is not None:
        Employee.objects.select_for_update(no_key=True, of=("self",)).filter(pk=person.pk).first()
    lock_store(office)


def check_lines(
    office: Office,
    person: Employee | None,
    lines: Iterable[Ask],
    at: datetime | date | None = None,
    *,
    but: uuid.UUID | None = None,
    lock: bool = False,
) -> list[Check]:
    """For each line: the limit that counts, what the person has drawn in the month of `at`, what is left, and whether
    the line is above it. `person` None: office use. `but`: the paper these lines belong to, which must not count
    itself. `lock`: this answer decides something (see `lock_person`)."""
    asks = list(lines)
    organization = office.organization
    if lock:
        lock_person(office, person)
    rows = selectors_limits.rows_for(organization, office, person)
    taken = selectors_limits.drawn(organization, office, person, at, but)
    pools = selectors_limits.pools_of(organization, {a.item for a in asks} | {d.item for d in taken})

    def rule_of(item: uuid.UUID, pool: uuid.UUID | None) -> PostLimit | None:
        return _find(rows, item, [pool] if pool else pools[item])

    rules = [rule_of(a.item, a.pool) for a in asks]

    def counts(d: Drawn, rule: PostLimit) -> bool:
        if rule.office_id is not None and d.office != rule.office_id:
            return False
        if rule.item_id is not None:
            return d.item == rule.item_id
        # an item with a limit of its own does not use up the limit of its category
        found = rule_of(d.item, d.pool)
        return found is not None and found.pool_id == rule.pool_id and found.employee_id == rule.employee_id

    out = []
    for ask, rule in zip(asks, rules, strict=True):
        if rule is None:
            used = sum(
                (d.qty for d in taken if d.item == ask.item and (ask.pool is None or d.pool in (None, ask.pool))), ZERO
            )
            out.append(Check(ask, None, ask.qty, max(used, ZERO), None, (), ZERO))
            continue
        asked = sum((a.qty for a, r in zip(asks, rules, strict=True) if r is rule), ZERO)
        used = max(sum((d.qty for d in taken if counts(d, rule)), ZERO), ZERO)
        rooms = []
        why = []
        if rule.per_issue is not None:
            rooms.append(rule.per_issue)
            if asked > rule.per_issue:
                why.append("issue")
        if rule.per_month is not None:
            rooms.append(max(rule.per_month - used, ZERO))
            if used + asked > rule.per_month:
                why.append("month")
        times = max(_times(asked, rule.per_issue), _times(used + asked, rule.per_month))
        # a month that is used up stops only a line that asks for something
        out.append(Check(ask, rule, asked, used, min(rooms), tuple(why) if ask.qty > 0 else (), times))
    return out


def check_for(actor: User, organization: Organization, given: dict[str, Any]) -> list[Check]:
    """The check of a paper that is still being written. `person` "me" (or nothing, for somebody who only asks for
    themselves), an employee, or empty for office use. Another person's figures are for those who work in the store."""

    def store(right: str) -> Office | None:
        found = org_selectors.office_qs(actor, organization, right)
        return found.filter(key=given["office"], warehouse__isnull=False).first()

    office = store(OUT) or store(ISSUE)
    works = office is not None
    office = office or store(CREATE)
    if office is None:
        raise NotFoundError()
    who = str(given.get("person") or "")
    mine = Employee.objects.filter(organization=organization, user=actor).first()
    if who == "me" or not works:
        if who not in ("", "me") and (mine is None or who != str(mine.pk)):
            raise PermissionDeniedError()
        person = mine
    elif who:
        person = Employee.objects.filter(organization=organization, pk=_uuid(who)).first()
        if person is None:
            raise NotFoundError()
    else:
        person = None
    pools = dict(StockPool.objects.for_org(organization).values_list("code", "pk"))
    items = {
        x.pk: x
        for x in Item.objects.filter(organization=organization, pk__in=[r["item"] for r in given["lines"]])
        .select_related("base_uom")
    }  # fmt: skip
    ft = set(masterdata_selectors.ft_in_unit_codes(organization))
    asks = []
    for row in given["lines"]:
        item = items.get(row["item"])
        if item is None:
            raise NotFoundError()
        asks.append(Ask(item.pk, _typed(row["qty"], item.base_uom.code in ft), pools.get(row.get("pool") or "")))
    day = given.get("day")
    return check_lines(office, person, asks, counts_on(office, day) if day else None, but=given.get("but"))


def _uuid(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        raise NotFoundError() from None


def _typed(raw: str, ft_in: bool) -> Decimal:
    """A quantity while it is being typed: what cannot be read yet counts as nothing."""
    try:
        value = parse_ft_in(raw) if ft_in else Decimal(raw.strip())
    except (ValueError, InvalidOperation):
        return ZERO
    return value if value is not None and value.is_finite() and 0 < value < MAX_QTY else ZERO


# ---------------------------------------------------------------- requisitions
def person_of(info: BrReqInfo) -> Employee | None:
    """Whose limit a requisition uses: the person it was written for, else the one who sent it."""
    if info.requester_employee_id:
        return info.requester_employee
    return Employee.objects.filter(organization_id=info.organization_id, user_id=info.requisition.requester_id).first()


def check_requisition(info: BrReqInfo, *, lock: bool = False) -> dict[int, Check]:
    """By line number. Once it is sent, what is about to be approved is checked, not what was asked."""
    lines = list(info.requisition.lines.order_by("line_no"))
    draft = info.requisition.state == RequisitionState.DRAFT
    asks = [Ask(x.item_id, x.base_qty if draft else x.approved_base_qty) for x in lines]
    checks = check_lines(info.office, person_of(info), asks, but=info.requisition_id, lock=lock)
    return {x.line_no: check for x, check in zip(lines, checks, strict=True)}


def steps_above(instance: ApprovalInstance, actor: User) -> list[str]:
    """BUG-201: the last approver of a requisition has answered. With a line still above its limit the AEN/SAEN decide
    too (`registry.more_steps`). Asked at the answer and not when it is sent: the SSAE may have cut the quantity down,
    and the person may have drawn more in between."""
    info = (
        BrReqInfo.objects.filter(organization=instance.organization, requisition_id=instance.document_id)
        .select_related("requisition", "office__organization", "requester_employee")
        .first()
    )
    if info is None:
        return []  # a requisition from outside BR's stores
    over = [c for c in check_requisition(info, lock=True).values() if c.over]
    return rulebook.above_limit(info.office, max(c.times for c in over), instance.rules) if over else []


def register() -> None:
    workflow_registry.register_more_steps("requisition", steps_above)


# ---------------------------------------------------------------- the Admin's changes
def _number(field: str, raw: Any) -> Decimal | None:
    if raw is None or str(raw).strip() == "":
        return None
    try:
        value = Decimal(str(raw).strip())
    except InvalidOperation:
        raise _invalid(field, "Enter a number.", "সংখ্যা লিখুন।") from None
    if not value.is_finite() or value < 0 or value >= MAX_QTY:
        raise _invalid(field, "The number is out of range.", "সংখ্যাটি সীমার বাইরে।", "out_of_range")
    return value.quantize(Decimal("0.001"))


def _state(row: PostLimit | None) -> dict[str, Any]:
    if row is None:
        return {}
    return {
        "post": row.post, "employee": str(row.employee_id or ""), "item": str(row.item_id or ""),
        "pool": str(row.pool_id or ""), "store": str(row.office_id or ""),
        "per_issue": "" if row.per_issue is None else str(row.per_issue),
        "per_month": "" if row.per_month is None else str(row.per_month), "active": row.is_active,
    }  # fmt: skip


def _target(organization: Organization, office: Office | None, data: dict[str, Any]) -> PostLimit:
    post, person = str(data.get("post") or ""), data.get("employee")
    item, pool = data.get("item"), data.get("pool")
    if bool(post) == bool(person):
        raise _invalid(
            "post", "Choose a post or a person, not both.", "পদ বা ব্যক্তি দিন, দুটো নয়।", "post_xor_person"
        )
    if post and post not in LimitPost.values:
        raise _invalid("post", "Unknown post.", "অজানা পদ।", "unknown_post")
    if bool(item) == bool(pool):
        raise _invalid(
            "item", "Choose an item or a category, not both.", "আইটেম বা ক্যাটাগরি দিন, দুটো নয়।", "item_xor_pool"
        )
    if person and not Employee.objects.filter(organization=organization, pk=person, is_active=True).exists():
        raise NotFoundError()
    if item and not Item.objects.filter(organization=organization, pk=item).exists():
        raise NotFoundError()
    if pool and not StockPool.objects.for_org(organization).filter(pk=pool, is_active=True).exists():
        raise NotFoundError()
    return PostLimit(
        organization=organization, office=office, post=post, employee_id=person or None, item_id=item or None,
        pool_id=pool or None,
    )  # fmt: skip


def same_target(row: PostLimit) -> PostLimit | None:
    """The limit in force for the same store, person or post, and item or category."""
    found = PostLimit.objects.filter(
        organization_id=row.organization_id, office=row.office_id, post=row.post, employee=row.employee_id,
        item=row.item_id, pool=row.pool_id, is_active=True,
    )  # fmt: skip
    return found.first()


@transaction.atomic
def save_limit(
    actor: User,
    organization: Organization,
    office: Office | None,
    data: dict[str, Any],
    limit_id: uuid.UUID | None = None,
) -> PostLimit:
    """Add a limit for a post or a person, or change the numbers of one. `office` None: it holds for every store."""
    if office is not None and office.warehouse_id is None:
        raise NotFoundError()
    if limit_id is None:
        row = _target(organization, office, data)
        if same_target(row) is not None:
            raise _invalid("item", "This limit is there already.", "এই সীমা আগেই আছে।", "limit_exists")
        row.created_by, before = actor, _state(None)
    else:
        found = (
            PostLimit.objects.select_for_update()
            .filter(organization=organization, office=office, pk=limit_id, is_active=True)
            .first()
        )
        if found is None:
            raise NotFoundError()
        row, before = found, _state(found)
    for field in ("per_issue", "per_month"):
        if field in data:
            setattr(row, field, _number(field, data[field]))
    if row.per_issue is None and row.per_month is None:
        raise _invalid("per_issue", "Give at least one limit.", "কমপক্ষে একটি সীমা দিন।", "no_measure")
    row.updated_by = actor
    row.save()
    audit.record(actor, "br_store.limit.saved", row, audit.diff(before, _state(row)), organization=organization)
    return row


@transaction.atomic
def remove_limit(actor: User, organization: Organization, limit_id: uuid.UUID) -> None:
    """Switch a limit off (it is kept for the history)."""
    row = PostLimit.objects.select_for_update().filter(organization=organization, pk=limit_id, is_active=True).first()
    if row is None:
        raise NotFoundError()
    before = _state(row)
    row.is_active, row.updated_by = False, actor
    row.save()
    audit.record(actor, "br_store.limit.removed", row, audit.diff(before, _state(row)), organization=organization)


@transaction.atomic
def copy_limits(
    actor: User, organization: Organization, source: Office | None, targets: list[Office], *, replace: bool = False
) -> dict[str, int]:
    """Copy the limits of the posts from one store to others. A store that already has a limit for the same thing keeps
    it unless `replace`. A person's own limit belongs to where they work and is not copied."""
    made = changed = skipped = 0
    rows = list(selectors_limits.limits(organization, source).filter(employee__isnull=True))
    for target in targets:
        if target.warehouse_id is None or (source is not None and target.pk == source.pk):
            continue
        for row in rows:
            data = {"post": row.post, "item": row.item_id, "pool": row.pool_id,
                    "per_issue": row.per_issue, "per_month": row.per_month}  # fmt: skip
            mine = same_target(_target(organization, target, data))
            if mine is None:
                save_limit(actor, organization, target, data)
                made += 1
            elif replace:
                save_limit(actor, organization, target, data, limit_id=mine.pk)
                changed += 1
            else:
                skipped += 1
    return {"created": made, "replaced": changed, "skipped": skipped}
