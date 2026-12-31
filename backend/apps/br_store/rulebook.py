# ruff: noqa: E501
"""The approval rules of every BR paper, in one place (docs/modules/approvals.md, D-BR-127).

`steps()` answers "who approves this paper, one after the other", from the kind of paper, the store, who entered it and
the rules in force when it was sent. `ask()` writes the answer down as an approval and is the only door to the approval
engine for a BR paper. No service, view or page decides on its own who approves.

The rules (docs/WORKFLOW.md):
- Nobody answers their own entry. The engine refuses it for everybody who wrote or changed the paper.
- If the Store In-Charge entered it, the In-Charge step is left out and the next one never is: with no other step set,
  the paper goes to the AEN/SAEN.
- AEN or SAEN: one answer is enough.
- Sending back and rejecting need a reason (the engine asks for it)."""

from __future__ import annotations

import uuid
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from apps.br_org import holders
from apps.br_org import selectors as org_selectors
from apps.br_org import services as org_services
from apps.br_org.approvals import DIVISION_POSTS, INCHARGE_POSTS, SUBDIV_POSTS, SUBDIV_RULE, ZONE_POSTS
from apps.br_org.models import Office
from apps.br_org.rules import setting
from apps.workflow import registry as workflow_registry
from apps.workflow.models import ApprovalInstance
from apps.workflow.services import engine
from core.accounts.models import User
from core.common.exceptions import UnprocessableError
from core.organizations.models import Organization

from . import chains

INCHARGE, SUBDIV, DIVISION, ZONE = "office_in_charge", "sub_division", "division", "zone"
ORDER = (INCHARGE, SUBDIV, DIVISION, ZONE)
REMINDER_RULE, DEN_RULE = "br.approval.reminder_days", "br.approval.den_after_days"
CE_RULE = "br.pr.ce_threshold"
EXCESS_RULE, EXCESS_TIMES_RULE = "br.approval.den_large_excess", "br.approval.large_excess_times"


@dataclass(frozen=True)
class Paper:
    """One kind of paper. `plan` is the full list of steps of docs/WORKFLOW.md; `chain` names the setting that holds
    it where the Admin may change it, `switch` the transaction type whose `br.enforce.incharge_<type>` decides about the
    In-Charge step (None: the step is as planned)."""

    code: str
    types: tuple[str, ...]  # the approval types of the engine
    name_bn: str
    plan: tuple[str, ...]
    chain: str = ""
    switch: str | None = None
    must: bool = True  # at least one step, whatever the settings say
    den_after: bool = False  # the DEN may answer the AEN/SAEN step when it waits too long
    less: bool = False  # an approver may approve a smaller quantity
    free: bool = False  # with the switch off nobody is asked, unless the In-Charge wrote it


PAPERS: dict[str, Paper] = {
    p.code: p
    for p in (
        Paper("stock_in", ("br_stock_in_incharge",), "স্টক ইন", (INCHARGE, SUBDIV), "br.chain.stock_in", "direct_in", den_after=True),
        # Within the limit nobody is asked: the In-Charge confirms a stock out with the code (13.3).
        Paper("direct_out_over", ("br_direct_out_tier",), "সরাসরি ইস্যু: সীমা অতিক্রম", (SUBDIV,), "br.chain.over_limit"),
        Paper("requisition", ("requisition",), "চাহিদাপত্র", (INCHARGE,), "", "req_issue", den_after=True, less=True, free=True),
        Paper("purchase", ("br_pr",), "ক্রয় চাহিদা", (SUBDIV, DIVISION), "br.chain.pr", less=True),
        Paper("unused_return", ("br_unused_return",), "অব্যবহৃত মাল ফেরত", (INCHARGE,)),
        Paper("damage", ("br_damage",), "ক্ষতি বাতিল", (SUBDIV,), "br.chain.damage", "damage", den_after=True),
        Paper("category_move", ("br_pool_move",), "ক্যাটাগরি স্থানান্তর", (SUBDIV,), "br.chain.pool_move", "pool_move", den_after=True),
        Paper("count", ("br_audit",), "মজুদ যাচাই সমন্বয়", (INCHARGE, SUBDIV), "br.chain.audit_adj", "audit_adj", den_after=True),
        Paper("opening", ("br_opening",), "প্রারম্ভিক মজুদ", (INCHARGE, SUBDIV), "br.chain.opening", "opening"),
        # The receiving store's AEN/SAEN. A transfer leaves with the code of the sending In-Charge (13.6), not a step.
        Paper("transfer_shortage", ("br_transfer_shortage",), "স্থানান্তরে ঘাটতি বা ক্ষতি", (SUBDIV,), "br.chain.damage", "damage"),
        Paper("return_reopen", ("br_return_reopen",), "রিটার্ন পুনরায় খোলা", (DIVISION,), "br.chain.return_reopen"),
        Paper("reversal", ("br_reversal",), "রিভার্সাল", (SUBDIV,), "br.chain.reversal"),
    )
}  # fmt: skip
BY_TYPE = {code: paper for paper in PAPERS.values() for code in paper.types}
RULE_KEYS = tuple(sorted({p.chain for p in PAPERS.values() if p.chain} | {CE_RULE, EXCESS_RULE, EXCESS_TIMES_RULE}))


@dataclass(frozen=True)
class Step:
    """One step and the posts that may answer it; one answer is enough."""

    resolver: str
    posts: tuple[str, ...]


def _rule(key: str, office: Office, rules: Mapping[str, Any] | None) -> Any:
    """The rule the paper was sent with; for a new paper the rule of today."""
    return rules[key] if rules is not None and key in rules else setting(key, office)


def _posts(resolver: str, office: Office, rules: Mapping[str, Any] | None) -> tuple[str, ...]:
    if resolver == SUBDIV:
        return SUBDIV_POSTS.get(str(_rule(SUBDIV_RULE, office, rules)), SUBDIV_POSTS["either"])
    return {INCHARGE: INCHARGE_POSTS, DIVISION: DIVISION_POSTS, ZONE: ZONE_POSTS}[resolver]


def above_limit(office: Office, times: Decimal, rules: Mapping[str, Any] | None = None) -> list[str]:
    """The steps for lines above their limit, the largest of them `times` its limit: the chain of the settings (AEN or
    SAEN), and the DEN as well for a large excess when `br.approval.den_large_excess` is on."""
    raw = str(_rule(PAPERS["direct_out_over"].chain, office, rules))
    found = [c.strip() for c in raw.split(",") if c.strip()] or [SUBDIV]
    if _rule(EXCESS_RULE, office, rules) and times > Decimal(int(_rule(EXCESS_TIMES_RULE, office, rules))):
        found += [c for c in (DIVISION,) if c not in found]
    return found


def plan(chain: Sequence[str], *, incharge: bool | None, by_incharge: bool, must: bool) -> list[str]:
    """The decision itself, without the database. `incharge` puts the In-Charge step first or takes it out (None: as in
    the chain). An In-Charge's own paper never gets that step, and with `must` it is never left without any."""
    steps = [c for c in chain if c in ORDER]
    if incharge is not None:
        steps = [*([INCHARGE] if incharge else []), *(c for c in steps if c != INCHARGE)]
    if by_incharge:
        steps = [c for c in steps if c != INCHARGE]
    return steps or ([SUBDIV] if must else [])


def steps(
    code: str,
    office: Office,
    *,
    by_incharge: bool = False,
    over: Iterable[str] = (),
    value: Decimal | None = None,
    unpriced: bool = False,
    switch: str = "",
    rules: Mapping[str, Any] | None = None,
) -> list[Step]:
    """Who approves this paper, one step after the other. `over`: the steps for lines above a limit (`above_limit`).
    `value`: what a purchase is worth. `unpriced`: a rate is missing, so nobody can say what it is worth and the CE
    decides as well. `switch`: the transaction type of this very paper (each kind of stock in has its own). `rules`: the settings the paper was sent with, when it is already under way.
    """
    paper = PAPERS[code]
    asked = [c for c in ORDER if c in set(over)]
    chain = asked or list(paper.plan)
    if not asked and paper.chain:
        chain = [c.strip() for c in str(_rule(paper.chain, office, rules)).split(",") if c.strip()] or chain
    if (
        code == "purchase"
        and ZONE not in chain
        and (unpriced or (value is not None and value > Decimal(int(_rule(CE_RULE, office, rules)))))
    ):
        chain.append(ZONE)  # fmt: skip
    asks_nobody = False
    if code == "stock_in" and not by_incharge and not _rule(f"br.approval.{switch or paper.switch}", office, rules):
        chain, asks_nobody = [c for c in chain if c != SUBDIV], True  # the In-Charge's own entry still goes there
    incharge = (  # lines above a limit go straight to who decides about them
        None
        if paper.switch is None or asked
        else bool(_rule(f"br.enforce.incharge_{switch or paper.switch}", office, rules))
    )
    must = paper.must and not asks_nobody and not (paper.free and incharge is False and not by_incharge)
    found = plan(chain, incharge=incharge, by_incharge=by_incharge, must=must)
    return [Step(c, _posts(c, office, rules)) for c in found]


def by_incharge(office: Office, writers: Collection[Any]) -> bool:
    """Did somebody who decides as this store's In-Charge now write the paper (an acting person too)?"""
    people = User.objects.filter(pk__in={x for x in writers if x is not None})
    return any(holders.is_in_charge(user, office.organization, office) for user in people)


def needs_incharge(actor: User, office: Office, code: str, *, switch: str = "") -> bool:
    """Will a paper this person sends wait for the Store In-Charge first?"""
    first = steps(code, office, by_incharge=by_incharge(office, [actor.pk]), switch=switch)[:1]
    return [s.resolver for s in first] == [INCHARGE]


def posts_as(owner: User | None, office: Office, permission: str) -> User:
    """In whose name an approved paper is posted: the person who wrote it, as the approver needs no stock right of the
    store. When that person has left the store meanwhile, the BR system actor; BR's audit names the approver."""
    if (
        owner is not None
        and owner.is_active
        and org_selectors.office_qs(owner, office.organization, permission).filter(pk=office.pk).exists()
    ):
        return owner
    return org_services.system_actor()


def writers(*ids: Any) -> frozenset[uuid.UUID]:
    """Everybody who wrote or changed a paper: none of them may answer it."""
    return frozenset(x for x in ids if x is not None)


def prepare(
    actor: User,
    organization: Organization,
    code: str,
    office: Office,
    *,
    written_by: Collection[Any],
    over: Iterable[str] = (),
    value: Decimal | None = None,
    unpriced: bool = False,
    switch: str = "",
    rules: Mapping[str, Any] | None = None,
) -> list[Step]:
    """Write the steps of this paper down for the engine, which reads them when the paper is sent. Empty: the rules ask
    nobody."""
    paper = PAPERS[code]
    own = by_incharge(office, written_by)
    found = steps(code, office, by_incharge=own, over=over, value=value, unpriced=unpriced, switch=switch, rules=rules)
    if found:
        chains.ensure_workflow(actor, organization, paper.types[0], office, [s.resolver for s in found], paper.name_bn)
    return found


@contextmanager
def sending(found: list[Step]) -> Iterator[None]:
    """Says which posts are meant when the engine finds nobody who may answer."""
    try:
        yield
    except UnprocessableError as refused:
        if refused.code != "no_approver":
            raise
        posts = " → ".join("/".join(s.posts) for s in found)
        raise UnprocessableError(
            f"Nobody can approve this paper now ({posts}): a post is empty, or only the person who wrote the paper "
            "holds it. Ask the Admin to name somebody.",
            message_bn=f"এখন এই কাগজ অনুমোদন করার মতো কেউ নেই ({posts}): পদটি খালি, অথবা যিনি কাগজটি লিখেছেন শুধু তিনিই ঐ পদে আছেন। "
            "অ্যাডমিনকে কাউকে দায়িত্ব দিতে বলুন।",
            code="no_approver",
        ) from refused


def ask(
    actor: User,
    organization: Organization,
    code: str,
    office: Office,
    document_id: uuid.UUID,
    *,
    own_scope: bool = True,
    **about: Any,
) -> ApprovalInstance | None:
    """Ask for the approval of a paper that is ready for it (`about`: see `prepare`). None: the rules ask nobody.
    `own_scope` False when the sender does not work in the store whose people decide (the receiver of a transfer that
    came in short), or already holds an answer."""
    found = prepare(actor, organization, code, office, **about)
    if not found:
        return None
    begin = engine.submit if own_scope else engine.start
    with sending(found):
        return begin(actor, organization, PAPERS[code].types[0], document_id)


def register() -> None:
    workflow_registry.keep_rules(REMINDER_RULE, DEN_RULE, *RULE_KEYS)
