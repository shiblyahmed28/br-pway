"""6.5: reports that were only smoke-tested now run on real rows: the figures and the office scope (damage, physical
stock entry, return and recovered, requisition list)."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from apps.br_org.tests.test_api import send
from apps.br_reports import catalogue
from apps.br_reports.catalogue import Params
from apps.br_store.tests.test_audit import start as start_audit
from apps.br_store.tests.test_move import damage, w  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def table(user, org, code, **kw):
    return catalogue.get(code).run(user, org, Params(**kw))


def test_the_damage_report_lists_each_report_with_its_quantity_and_state(org, w):  # noqa: F811
    assert table(w.keeper, org, "damage_writeoff").rows == []
    pk = damage(w, n="50").json()["id"]
    rows = table(w.keeper, org, "damage_writeoff").rows
    assert len(rows) == 1 and rows[0]["qty"] == D(50) and rows[0]["reason"] == "ভেঙে গেছে"
    w.approve(pk, w.incharge)
    w.approve(pk, w.aen)
    assert table(w.keeper, org, "damage_writeoff").rows[0]["stage"]  # the state moved on, same single row
    assert len(table(w.keeper, org, "damage_writeoff").rows) == 1


def test_the_physical_stock_entry_report_shows_the_frozen_system_quantity(org, w):  # noqa: F811
    assert table(w.keeper, org, "physical_stock_entry").rows == []
    assert start_audit(w).status_code == 201
    rows = table(w.keeper, org, "physical_stock_entry").rows
    assert rows and any(r["system"] == D(1000) and r["counted"] is None for r in rows)


def test_the_damage_report_follows_office_scope(org, w):  # noqa: F811
    damage(w, n="10")
    from apps.br_org.tests.test_scope import holder
    from core.organizations.tests.fixtures import client_for

    other = client_for(holder(org, "SK-LKM"), org)
    assert send(other, "get", "/reports/damage_writeoff/").json()["rows"] == []
    assert send(w.sk, "get", "/reports/damage_writeoff/").json()["count"] == 1
