"""The rule book against its table in docs/modules/approvals.md: every kind of paper, each column (13.1, CO-203)."""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import pytest
from django.conf import settings

from apps.br_items.tests.world import build_store
from apps.br_store import policy, rulebook, services_out
from apps.br_store.rulebook import DIVISION, INCHARGE, SUBDIV, ZONE
from apps.br_transfer import services as transfer_services

pytestmark = pytest.mark.django_db

ROOT = Path(settings.BASE_DIR)
DOCS = next(p for p in (Path("/docs"), ROOT.parent / "docs") if (p / "WORKFLOW.md").exists())


@pytest.fixture
def store(org):
    return build_store(org)


def _table() -> dict[str, list[str]]:
    text = (DOCS / "modules" / "approvals.md").read_text(encoding="utf-8")
    part = text.split("<!-- rulebook:start -->")[1].split("<!-- rulebook:end -->")[0]
    rows = [[c.strip() for c in line.strip("|\n ").split("|")] for line in part.strip().splitlines()[2:]]
    return {re.sub("`", "", r[1]): r[2:] for r in rows}


TABLE = _table()


def _said(found: list[rulebook.Step]) -> str:
    return " → ".join("/".join(s.posts) for s in found) or "-"


def test_the_table_and_the_code_know_the_same_papers():
    assert set(TABLE) == set(rulebook.PAPERS)


@pytest.mark.parametrize("code", sorted(TABLE))
def test_each_row_of_the_table(code, store):
    keeper, ssae, less, den = TABLE[code]
    assert _said(rulebook.steps(code, store.office)) == keeper
    assert _said(rulebook.steps(code, store.office, by_incharge=True)) == ssae
    paper = rulebook.PAPERS[code]
    assert ("yes" if paper.less else "no") == less
    assert ("yes" if paper.den_after else "no") == den


def test_every_approval_type_of_br_is_in_the_rule_book():
    from apps.workflow import registry

    ours = {t.code for t in registry.all_types() if t.code.startswith("br_")} | {"requisition"}
    # nobody is asked this way any more; papers that were waiting when 13.3 and 13.6 came can be answered
    old = {services_out.INCHARGE_TYPE, transfer_services.DISPATCH_TYPE}
    assert ours - old == set(rulebook.BY_TYPE) and old <= ours


@pytest.mark.parametrize(
    ("chain", "incharge", "by_incharge", "must", "expected"),
    [
        ([INCHARGE, SUBDIV], True, False, True, [INCHARGE, SUBDIV]),
        ([SUBDIV], True, False, True, [INCHARGE, SUBDIV]),  # the store's switch puts the step first
        ([SUBDIV, INCHARGE], True, False, True, [INCHARGE, SUBDIV]),  # never twice, never late
        ([INCHARGE, SUBDIV], False, False, True, [SUBDIV]),
        ([INCHARGE, SUBDIV], True, True, True, [SUBDIV]),  # their own paper: the next step is never skipped
        ([INCHARGE], None, True, True, [SUBDIV]),  # only their own step: the AEN/SAEN is asked instead
        ([INCHARGE], True, True, False, []),
        ([INCHARGE], False, False, True, [SUBDIV]),  # never without a step
        ([INCHARGE, "nonsense"], None, False, True, [INCHARGE]),
    ],
)
def test_plan(chain, incharge, by_incharge, must, expected):
    assert rulebook.plan(chain, incharge=incharge, by_incharge=by_incharge, must=must) == expected


def _codes(*args, **kwargs):
    return [s.resolver for s in rulebook.steps(*args, **kwargs)]


@pytest.mark.setting("br.pr.ce_threshold")
def test_a_dear_purchase_goes_to_the_ce(store):
    assert _codes("purchase", store.office, value=Decimal(2_000_000)) == [SUBDIV, DIVISION]
    assert _codes("purchase", store.office, value=Decimal(2_000_001)) == [SUBDIV, DIVISION, ZONE]


def test_the_tiers_of_a_limit_decide_in_their_order(store):
    assert _codes("direct_out_over", store.office, over=["zone", "sub_division"]) == [SUBDIV, ZONE]
    assert _codes("direct_out_over", store.office) == [SUBDIV]


def test_a_paper_keeps_the_rules_it_was_sent_with(store):
    """The settings of today do not touch a paper that is under way."""
    rules = {"br.chain.damage": "division", "br.enforce.incharge_damage": True, "br.approver.subdiv": "aen"}
    assert _codes("damage", store.office, rules=rules) == [INCHARGE, DIVISION]
    (step,) = rulebook.steps("category_move", store.office, rules=rules)
    assert step.posts == ("AEN",)


def test_the_settings_page_edits_only_chains_the_rule_book_reads():
    assert {key for key, _ in policy.CHAINS.values()} <= set(rulebook.RULE_KEYS)
