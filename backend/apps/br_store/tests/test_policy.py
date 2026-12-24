# ruff: noqa: E501
"""4.1: the policy decisions. The pure functions (`pick`, `adjust_chain`, `evaluate`) are tested case by case; the
fetching ones (`incharge_required`, `inspection_required`, `limit_for`, `check_line`, `chain_for`) against real rows."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from apps.br_items.tests.world import build_store
from apps.br_store import policy, services
from apps.br_store.models import IssueLimit
from apps.br_store.policy import Limit, Used
from core.settings_registry import services as settings_services

pytestmark = pytest.mark.django_db


# ---------------------------------------------------------------- pure: enforcement and chains
@pytest.mark.parametrize(
    ("override", "default", "expected"),
    [
        (None, True, True),
        (None, False, False),
        (True, False, True),
        (False, True, False),
        (True, True, True),
        (False, False, False),
    ],
)
def test_an_override_wins_and_none_follows_the_default(override, default, expected):
    assert policy.pick(override, default) is expected


@pytest.mark.parametrize(
    ("chain", "incharge", "expected"),
    [
        (["office_in_charge", "sub_division"], True, ["office_in_charge", "sub_division"]),
        (["sub_division"], True, ["office_in_charge", "sub_division"]),  # added first when missing
        (["sub_division", "office_in_charge"], True, ["office_in_charge", "sub_division"]),  # and moved first
        (["office_in_charge", "sub_division"], False, ["sub_division"]),  # taken out when off
        (["sub_division", "division"], False, ["sub_division", "division"]),
        (["sub_division", "division"], None, ["sub_division", "division"]),  # no switch for this document
        (["office_in_charge", "division"], None, ["office_in_charge", "division"]),
        ([], True, ["office_in_charge"]),
        ([], False, []),
    ],
)
def test_the_incharge_switch_puts_the_first_step_in_or_takes_it_out(chain, incharge, expected):
    assert policy.adjust_chain(chain, incharge) == expected


# ---------------------------------------------------------------- pure: limits, tiers
TIERS = ((D(1), "sub_division"), (D(3), "division"))
ERC = Limit(per_issue_qty=D(500), per_month_qty=D(4000), tiers=TIERS)


def check(limit, qty, value=None, used=None):
    return policy.evaluate(limit, D(qty), None if value is None else D(value), used or Used())


def test_without_a_limit_everything_is_within():
    assert check(None, 10**9)["status"] == "within"
    assert check(Limit(), 10**9)["status"] == "within"  # a limit row with no number limits nothing


@pytest.mark.parametrize(("qty", "status"), [(1, "within"), (500, "within"), ("500.001", "over"), (1500, "over")])
def test_the_per_issue_quantity_limit(qty, status):
    assert check(ERC, qty)["status"] == status


def test_the_month_counts_what_was_already_issued():
    assert check(ERC, 400, used=Used(qty=D(3600)))["status"] == "within"  # 4000 exactly
    assert check(ERC, 400, used=Used(qty=D(3601)))["status"] == "over"
    assert check(ERC, 100, used=Used(qty=D(3950)))["tier_resolvers"] == ["sub_division"]


def test_value_limits_need_a_value():
    by_value = Limit(per_issue_value=D(5000), per_month_value=D(40000), tiers=TIERS)
    assert check(by_value, 1_000_000)["status"] == "within"  # no value given: the value limits are not applied
    assert check(by_value, 1, 5000)["status"] == "within"
    assert check(by_value, 1, "5000.01")["status"] == "over"
    assert check(by_value, 1, 100, Used(value=D(39950)))["status"] == "over"


def test_an_unknown_cost_under_a_value_limit_goes_to_the_first_tier():
    """4.2 / D-BR-078: the value limit cannot be checked, so a person decides; quantity-only limits are not touched."""
    by_value = Limit(per_issue_qty=D(10), per_month_value=D(40000), tiers=TIERS)
    out = policy.evaluate(by_value, D(1), D(0), Used(), cost_known=False)
    assert (out["status"], out["reason"], out["tier_resolvers"]) == ("over", "cost_unknown", ["sub_division"])
    far = policy.evaluate(by_value, D(40), D(0), Used(), cost_known=False)
    assert far["tier_resolvers"] == ["sub_division", "division"]  # x4 by quantity still decides the chain
    assert policy.evaluate(ERC, D(1), D(0), Used(), cost_known=False)["status"] == "within"


def test_the_worst_measure_decides_the_factor():
    both = Limit(per_issue_qty=D(10), per_issue_value=D(100), tiers=TIERS)
    out = check(both, 20, 450)  # x2 by quantity, x4.5 by value
    assert out["factor"] == D("4.5") and out["tier_resolvers"] == ["sub_division", "division"]


@pytest.mark.parametrize(
    ("qty", "resolvers"),
    [
        (500, []),
        (501, ["sub_division"]),
        (1500, ["sub_division"]),
        ("1500.001", ["sub_division", "division"]),
        (9000, ["sub_division", "division"]),
    ],
)
def test_the_tiers_grow_with_the_excess(qty, resolvers):
    assert check(ERC, qty)["tier_resolvers"] == resolvers


def test_tiers_are_sorted_and_repeated_resolvers_appear_once():
    assert (
        policy.parse_tiers(
            [{"over_factor": "3", "resolver": "division"}, {"over_factor": "1", "resolver": "sub_division"}]
        )
        == TIERS
    )
    twice = Limit(per_issue_qty=D(1), tiers=((D(1), "division"), (D(2), "division")))
    assert check(twice, 10)["tier_resolvers"] == ["division"]


def test_over_a_limit_without_tiers_is_over_with_nobody_named():
    out = check(Limit(per_issue_qty=D(1)), 5)
    assert out["status"] == "over" and out["tier_resolvers"] == []


def test_a_limit_of_zero_allows_nothing():
    zero = Limit(per_issue_qty=D(0), tiers=TIERS)
    assert check(zero, 0)["status"] == "within"
    assert check(zero, 1)["status"] == "over" and check(zero, 1)["tier_resolvers"] == ["sub_division", "division"]


# ---------------------------------------------------------------- with rows: enforcement
@pytest.fixture
def store(org):
    return build_store(org)


def test_incharge_follows_the_default_then_the_office_override(org, store):
    office = store.office
    assert (
        policy.incharge_required(office, "direct_out") is True and policy.incharge_required(office, "return") is False
    )
    services.save_override(store.actor, org, office, "direct_out", incharge=False, inspection=None, reason="one person")
    assert policy.incharge_required(office, "direct_out") is False
    assert policy.incharge_required(office, "damage") is True  # other types keep the default
    settings_services.set_value(store.actor, "br.enforce.incharge_return", True, organization=org)
    assert policy.incharge_required(office, "return") is True  # the default moved, no override here
    services.save_override(store.actor, org, office, "direct_out", incharge=None, inspection=None)  # both None: removed
    assert policy.incharge_required(office, "direct_out") is True


def test_an_override_is_for_one_office_only(org, store):
    from apps.br_org.models import Office

    other = Office.objects.get(organization=org, key="SSAE/WAY-LKM")
    services.save_override(store.actor, org, store.office, "opening", incharge=False, inspection=None)
    assert (
        policy.incharge_required(store.office, "opening") is False
        and policy.incharge_required(other, "opening") is True
    )


def test_an_unknown_transaction_type_is_refused(org, store):
    with pytest.raises(ValueError):
        policy.incharge_required(store.office, "nonsense")


def test_inspection_follows_default_override_and_minimum_value(org, store):
    office = store.office
    assert policy.inspection_required(office, 10**9) is False  # off by default
    settings_services.set_value(store.actor, "br.enforce.inspection_transfer", True, organization=org)
    assert policy.inspection_required(office, 500_001) is True
    assert policy.inspection_required(office, 500_000) is False  # only above the minimum
    assert policy.inspection_required(office, None) is True  # an unknown value is inspected
    settings_services.set_value(store.actor, "br.inspection.min_value", 0, organization=org)
    assert policy.inspection_required(office, 1) is True  # 0: every transfer
    services.save_override(store.actor, org, office, policy.INSPECTION_TXN, incharge=None, inspection=False)
    assert policy.inspection_required(office, 10**9) is False  # the office switched it off
    services.save_override(store.actor, org, office, policy.INSPECTION_TXN, incharge=None, inspection=True)
    settings_services.set_value(store.actor, "br.enforce.inspection_transfer", False, organization=org)
    assert policy.inspection_required(office, 1) is True  # on at the office although off by default


# ---------------------------------------------------------------- with rows: limits and chains
def test_the_item_limit_wins_over_the_pool_limit(org, store):
    office, pool = store.office, store.pool("IMP")
    services.save_limit(store.actor, org, office, {"pool": pool.pk, "per_issue_qty": D(100), "tiers": []})
    assert getattr(policy.limit_for(office, store.item, pool), "per_issue_qty", None) == D(100)  # the pool row governs
    services.save_limit(store.actor, org, office, {"item": store.item.pk, "per_issue_qty": D(10), "tiers": []})
    assert getattr(policy.limit_for(office, store.item, pool), "per_issue_qty", None) == D(
        10
    )  # the item's own row first
    assert getattr(policy.limit_for(office, store.item, store.pool("PET")), "per_issue_qty", None) == D(
        10
    )  # item row in any pool
    other = build_store(org, name="Other").item
    assert getattr(policy.limit_for(office, other, pool), "per_issue_qty", None) == D(
        100
    )  # another item falls back to the pool
    assert policy.limit_for(office, other, store.pool("PET")) is None


def test_a_limit_belongs_to_one_office(org, store):
    from apps.br_org.models import Office

    other = Office.objects.get(organization=org, key="SSAE/WAY-LKM")
    services.save_limit(store.actor, org, store.office, {"item": store.item.pk, "per_issue_qty": D(10)})
    assert policy.limit_for(other, store.item, store.pool("IMP")) is None


def test_check_line_reads_the_row_and_the_month(org, store):
    services.save_limit(
        store.actor, org, store.office,
        {"item": store.item.pk, "per_issue_qty": D(500), "per_month_qty": D(4000), "tiers": [{"over_factor": "1", "resolver": "sub_division"}]},
    )  # fmt: skip
    pool = store.pool("IMP")
    assert policy.check_line(store.office, store.item, pool, D(500))["status"] == "within"
    over = policy.check_line(store.office, store.item, pool, D(600), None, Used(qty=D(0)))
    assert over["status"] == "over" and over["tier_resolvers"] == ["sub_division"]
    assert policy.check_line(store.office, store.item, pool, D(100), None, Used(qty=D(3950)))["status"] == "over"
    row = IssueLimit.objects.get(office=store.office)
    services.remove_limit(store.actor, org, store.office, row.pk)  # a removed limit no longer applies
    assert policy.check_line(store.office, store.item, pool, D(10**6))["status"] == "within"


def test_chain_for_reads_the_setting_and_the_incharge_switch(org, store):
    office = store.office
    assert policy.chain_for("damage", office) == ["office_in_charge", "sub_division"]
    services.save_override(store.actor, org, office, "damage", incharge=False, inspection=None)
    assert policy.chain_for("damage", office) == ["sub_division"]
    services.save_chain(store.actor, org, "damage", ["sub_division", "division"])
    services.save_override(store.actor, org, office, "damage", incharge=True, inspection=None)
    assert policy.chain_for("damage", office) == ["office_in_charge", "sub_division", "division"]
    assert policy.chain_for("opening", office) == ["office_in_charge", "sub_division"]
    assert policy.chain_for("over_limit", office) == []  # no In-Charge step; the tiers of the limit decide when empty
    services.save_chain(store.actor, org, "over_limit", ["sub_division", "division"])
    assert policy.chain_for("over_limit", office) == ["sub_division", "division"]


def test_the_opening_chain_follows_the_stores_own_incharge_switch(org, store):
    from apps.br_items import services_opening

    assert services_opening.chain_for(org, store.office) == ["office_in_charge", "sub_division"]
    services.save_override(store.actor, org, store.office, "opening", incharge=False, inspection=None)
    assert services_opening.chain_for(org, store.office) == ["sub_division"]
