"""4.1: the switches of a store against real rows. Limits: test_limits. Who approves: test_rulebook."""

from __future__ import annotations

import pytest

from apps.br_items.tests.world import build_store
from apps.br_store import policy, rulebook, services
from core.settings_registry import services as settings_services

pytestmark = pytest.mark.django_db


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
    assert policy.incharge_required(office, "audit_adj") is True  # other types keep the default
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


@pytest.mark.setting("br.enforce.inspection_transfer", "br.inspection.min_value")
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


# ---------------------------------------------------------------- with rows: chains
def test_the_chain_follows_the_setting_and_the_stores_own_switch(org, store):
    def chain(code):
        return [x.resolver for x in rulebook.steps(code, store.office)]

    def switch(txn, on):
        services.save_override(store.actor, org, store.office, txn, incharge=on, inspection=None)

    assert chain("damage") == ["sub_division"]
    switch("damage", True)
    services.save_chain(store.actor, org, "damage", ["sub_division", "division"])
    assert chain("damage") == ["office_in_charge", "sub_division", "division"]
    assert chain("opening") == ["office_in_charge", "sub_division"]
    switch("opening", False)
    assert chain("opening") == ["sub_division"]
    services.save_chain(store.actor, org, "over_limit", ["sub_division", "division"])
    assert chain("direct_out_over") == ["sub_division", "division"]
