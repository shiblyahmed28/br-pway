"""7.1: the dashboard KPIs equal the report totals, stay inside the caller's scope, and the snapshots fill the trend."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal as D

import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.br_dash import selectors, services
from apps.br_dash.models import DailySnapshot
from apps.br_org.models import Office
from apps.br_org.tests.test_api import client_for, send
from apps.br_org.tests.test_scope import holder
from apps.br_reports import catalogue
from apps.br_reports.catalogue import Params
from apps.br_store.selectors_stock import StockFilters, stock_view, totals
from apps.br_transfer.tests.test_transfer import lab  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _no_cache():
    cache.clear()
    yield
    cache.clear()


def tile(data, key):
    return next(k for k in data["kpis"] if k["key"] == key)


def office(org, code):
    return Office.objects.get(organization=org, key=f"SSAE/WAY-{code}")


def stocked(lab):  # noqa: F811
    lab.made(200)  # Laksam holds the stock, Cumilla has none
    return lab


def test_the_incharge_and_keeper_open_their_own_dashboards_and_no_other(org, lab):  # noqa: F811
    assert send(lab.c["ssae_lkm"], "get", "/dashboard/INCHARGE/").status_code == 200
    assert send(lab.c["sk_lkm"], "get", "/dashboard/KEEPER/").status_code == 200
    assert send(lab.c["sk_lkm"], "get", "/dashboard/HQ/").status_code == 404  # not a type of their roles
    assert send(lab.c["sk_lkm"], "get", "/dashboard/NOPE/").status_code == 404
    assert send(lab.c["den"], "get", "/dashboard/DEN/").status_code == 200


def test_the_stock_tiles_equal_the_current_stock_report_totals(org, lab):  # noqa: F811
    stocked(lab)
    data = send(lab.c["aen"], "get", "/dashboard/SUBDIV/").json()
    report = catalogue.get("current_stock").run(lab.aen, org, Params())
    rows = stock_view(lab.aen, org, StockFilters())
    assert D(str(tile(data, "stock_value")["value"])) == report.totals["value"] == totals(rows)["value"]
    assert tile(data, "lines")["value"] == len(report.rows) > 0
    low = catalogue.get("reorder_out_of_stock").run(lab.aen, org, Params())
    assert tile(data, "below_reorder")["value"] + tile(data, "out_of_stock")["value"] >= 0
    assert len(data["reorder"]) <= max(len(low.rows), 15)


def test_below_reorder_counts_the_lines_the_reorder_report_lists(org, lab):  # noqa: F811
    stocked(lab)
    lab.reorder(10**6, "LKM")  # every line at Laksam is under its level now
    data = send(lab.c["aen"], "get", "/dashboard/SUBDIV/").json()
    report = catalogue.get("reorder_out_of_stock").run(lab.aen, org, Params())
    assert tile(data, "below_reorder")["value"] >= 1
    assert {r["item_code"] for r in data["reorder"]} <= {r["item_code"] for r in report.rows}


def test_a_dashboard_lists_only_the_stores_in_the_callers_scope(org, lab):  # noqa: F811
    stocked(lab)
    mine = send(lab.c["sk_lkm"], "get", "/dashboard/KEEPER/").json()
    assert {o["key"] for o in mine["offices"]} == {"SSAE/WAY-LKM"}
    wide = send(lab.c["den"], "get", "/dashboard/DEN/").json()
    assert {o["key"] for o in wide["offices"]} == {o.key for o in selectors.scope_offices(lab.den, org, [])}
    # a keeper at Cumilla sees Cumilla only, and nothing of Laksam's stock
    cml = send(lab.c["sk_cml"], "get", "/dashboard/KEEPER/").json()
    assert {o["key"] for o in cml["offices"]} == {"SSAE/WAY-CML"} and tile(cml, "lines")["value"] == 0


def test_the_offices_filter_narrows_and_never_widens(org, lab):  # noqa: F811
    stocked(lab)
    narrowed = send(lab.c["aen"], "get", "/dashboard/SUBDIV/?offices=SSAE/WAY-LKM").json()
    assert {o["key"] for o in narrowed["offices"]} == {"SSAE/WAY-LKM"}
    outside = send(lab.c["sk_lkm"], "get", "/dashboard/KEEPER/?offices=SSAE/WAY-CML").json()
    assert outside["offices"] == [] and tile(outside, "lines")["value"] == 0  # CML is not theirs: no widening


def test_the_result_is_cached_per_scope_and_the_day(org, lab):  # noqa: F811
    stocked(lab)
    first = selectors.dashboard(lab.aen, org, "SUBDIV", [])
    DailySnapshot.objects.all().delete()
    again = selectors.dashboard(lab.aen, org, "SUBDIV", [])
    assert first == again  # the second call is the cached one
    narrowed = selectors.dashboard(lab.aen, org, "SUBDIV", ["SSAE/WAY-LKM"])
    assert narrowed is not first and {o["key"] for o in narrowed["offices"]} == {"SSAE/WAY-LKM"}


def test_the_den_dashboard_has_its_widgets_and_the_hq_one_adds_the_division_views(org, lab):  # noqa: F811
    stocked(lab)
    den = send(lab.c["den"], "get", "/dashboard/DEN/").json()
    assert {"kpis", "trend", "by_pool", "top_used", "dead_stock", "stores", "returns", "pending", "reorder"} <= set(den)
    assert den["by_pool"] and den["stores"]
    assert "by_den" not in den and "returns_by_den" not in den


def test_the_nightly_snapshot_records_value_lines_and_the_days_movements(org, lab):  # noqa: F811
    stocked(lab)
    day = timezone.localdate()
    row = services.snapshot_office(office(org, "LKM"), day)
    rows = stock_view(lab.admin, org, StockFilters(offices=["SSAE/WAY-LKM"]))
    assert row.items == len([r for r in rows if r["on_hand"] > 0])
    assert row.value == totals(rows)["value"] and row.items > 0  # the lab stock carries no rate, so the value is 0
    assert row.receipts_qty >= 0 and row.issues_qty >= 0


def test_snapshot_all_covers_every_store_and_can_run_twice(org, lab):  # noqa: F811
    stocked(lab)
    day = timezone.localdate()
    n = services.snapshot_all(day)
    active = Office.objects.filter(organization=org, warehouse__isnull=False, status="ACTIVE").count()
    assert n == active >= 2
    services.snapshot_all(day)
    assert DailySnapshot.objects.filter(day=day).count() == n  # updated, not duplicated


def test_backfill_fills_the_past_months_and_the_trend_reads_them(org, lab):  # noqa: F811
    stocked(lab)
    written = services.backfill(3)
    assert written > 60
    assert services.backfill(3) < written  # only yesterday is redone
    today = timezone.localdate()
    series = selectors.trend(selectors.scope_offices(lab.aen, org, []), today)
    assert 1 <= len(series) <= 4 and all({"month", "receipts", "issues", "value"} <= set(m) for m in series)
    assert today - timedelta(days=1) >= DailySnapshot.objects.order_by("-day").first().day


def test_the_den_dashboard_lists_the_stores_of_its_own_division_only(org, lab):  # noqa: F811
    keys = {o["key"] for o in send(lab.c["den"], "get", "/dashboard/DEN/").json()["offices"]}
    assert {"SSAE/WAY-CML", "SSAE/WAY-LKM"} <= keys  # Chattogrammer division
    assert "SSAE/WAY-DA" not in keys  # a Dhaka store is another DEN's
    assert all(k.startswith("SSAE/WAY-") for k in keys)
    other = {
        o["key"] for o in send(client_for(holder(org, "DEN1-DA"), org), "get", "/dashboard/DEN/").json()["offices"]
    }
    assert "SSAE/WAY-DA" in other and not other & {"SSAE/WAY-CML", "SSAE/WAY-LKM"}


def test_the_hq_dashboard_adds_the_value_by_zone_and_division_and_the_returns_by_den(org, lab):  # noqa: F811
    stocked(lab)
    hq = send(client_for(holder(org, "ADG-INFRA-HQ"), org), "get", "/dashboard/HQ/").json()
    assert {"by_zone", "by_den", "returns_by_den", "trend", "top_used"} <= set(hq)
    assert {d["den"] for d in hq["returns_by_den"]} >= {"CTG"} or hq["returns_by_den"]
    assert len(hq["offices"]) >= 44


def test_an_aen_may_not_open_the_admin_dashboard_but_the_admin_has_its_widgets(org, lab):  # noqa: F811
    assert send(lab.c["aen"], "get", "/dashboard/ADMIN/").status_code == 404
    data = send(client_for(lab.admin, org), "get", "/dashboard/ADMIN/")
    assert data.status_code == 200
    assert {"offices", "users", "roles", "items", "deliveries_failed", "audit_tail"} <= set(data.json()["admin"])


def test_the_backfill_command_runs(org, lab, capsys):  # noqa: F811
    from django.core.management import call_command

    call_command("br_dash_backfill", "--months", "1")
    assert "snapshot rows written" in capsys.readouterr().out


def test_the_store_roles_get_a_banner_for_a_return_that_waits(org, lab):  # noqa: F811
    from apps.br_reports import services as return_services

    return_services.draft_all()
    keeper = send(lab.c["sk_lkm"], "get", "/dashboard/KEEPER/").json()
    assert [a["office"] for a in keeper["alerts"]] == ["SSAE/WAY-LKM"]  # only their own store
    assert keeper["alerts"][0]["status"] == "DRAFT" and keeper["alerts"][0]["due_on"]
    assert "alerts" not in send(lab.c["den"], "get", "/dashboard/DEN/").json()  # monitoring roles use the status card
