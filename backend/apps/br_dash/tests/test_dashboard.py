"""7.1: the dashboard KPIs equal the report totals, stay inside the caller's scope, and the snapshots fill the trend."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D

import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.br_dash import selectors, services
from apps.br_dash.models import DailySnapshot
from apps.br_org.models import Office
from apps.br_org.tests.found import found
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
    report = found(catalogue.get("current_stock")).run(lab.aen, org, Params())
    rows = stock_view(lab.aen, org, StockFilters())
    assert D(str(tile(data, "stock_value")["value"])) == report.totals["value"] == totals(rows)["value"]
    assert tile(data, "lines")["value"] == len(report.rows) > 0
    low = found(catalogue.get("reorder_out_of_stock")).run(lab.aen, org, Params())
    assert tile(data, "below_reorder")["value"] + tile(data, "out_of_stock")["value"] == len(low.rows)  # no overlap


def test_below_reorder_counts_the_lines_the_reorder_report_lists(org, lab):  # noqa: F811
    stocked(lab)
    lab.reorder(10**6, "LKM")  # every line at Laksam is under its level now
    data = send(lab.c["aen"], "get", "/dashboard/SUBDIV/").json()
    report = found(catalogue.get("reorder_out_of_stock")).run(lab.aen, org, Params())
    assert tile(data, "below_reorder")["value"] >= 1
    assert {r["item_code"] for r in data["reorder"]} <= {r["item_code"] for r in report.rows}


def test_each_stock_tile_opens_exactly_the_lines_it_counts(org, lab):  # noqa: F811
    """7.1 S4 / D-BR-069: each tile opens its own list; in-transit opens only the orders on the road."""
    stocked(lab)
    lab.reorder(10**6, "LKM")
    data = send(lab.c["aen"], "get", "/dashboard/SUBDIV/").json()
    below, out = tile(data, "below_reorder"), tile(data, "out_of_stock")
    assert "state=below" in below["link"] and "state=out" in out["link"]
    assert "stage=IN_TRANSIT" in tile(data, "in_transit")["link"]
    for state, kpi in (("below", below), ("out", out)):
        rows = found(catalogue.get("reorder_out_of_stock")).run(lab.aen, org, Params(state=state)).rows
        assert len(rows) == kpi["value"], state
    assert (
        found(catalogue.get("transfer_report")).run(lab.aen, org, Params(stage="IN_TRANSIT")).rows == []
    )  # none dispatched yet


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
    services.snapshot_all(timezone.localdate() - timedelta(days=1))
    first = selectors.dashboard(lab.aen, org, "SUBDIV", [])
    assert first["trend"]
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
    assert all(p["name_bn"] and p["name_en"] for p in den["by_pool"])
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
    stores = Office.objects.filter(organization=org, warehouse__isnull=False).count()
    assert n == stores >= 2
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
    assert today - timedelta(days=1) >= found(DailySnapshot.objects.order_by("-day").first()).day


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
    assert {"by_zone", "by_den", "returns_by_den", "trend", "top_used", "stores"} <= set(hq)
    assert "DEN1-CTG" in {d["den"] for d in hq["returns_by_den"]}
    assert len(hq["offices"]) >= 44 and len(hq["stores"]) == len(hq["offices"])  # the stores table (7.2)
    # a store that did not start yet is marked, so its zeros are not read as an empty store (12.3)
    states = dict(Office.objects.filter(level__is_store=True).values_list("key", "status"))
    assert {r["office"]: r["live"] for r in hq["stores"]} == {
        r["office"]: states[r["office"]] == "LIVE" for r in hq["stores"]
    }
    assert {r["live"] for r in hq["stores"]} == {True, False}


def test_an_aen_may_not_open_the_admin_dashboard_but_the_admin_has_its_widgets(org, lab):  # noqa: F811
    assert send(lab.c["aen"], "get", "/dashboard/ADMIN/").status_code == 404
    data = send(client_for(lab.admin, org), "get", "/dashboard/ADMIN/")
    assert data.status_code == 200
    assert {"offices", "users", "roles", "items", "deliveries_failed", "audit_tail"} <= set(data.json()["admin"])
    assert "kpis" not in data.json()  # the Admin screen shows no stock tiles, so they are not computed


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


# ---------------------------------------------------------------- phase 7 audit fixes
def test_the_window_is_exactly_twelve_months():
    from datetime import date

    assert services.window_start(date(2026, 12, 23)) == date(2026, 1, 1)
    assert services.window_start(date(2026, 1, 5)) == date(2025, 2, 1)
    assert services.window_start(date(2026, 3, 31), 3) == date(2026, 1, 1)


def test_the_trend_never_has_more_than_twelve_months(org, lab):  # noqa: F811
    stocked(lab)
    services.backfill(14)
    series = selectors.trend(selectors.scope_offices(lab.aen, org, []), timezone.localdate())
    months = [m["month"] for m in series]
    assert len(months) == len(set(months)) <= 12


def test_a_store_that_ran_down_to_nothing_shows_zero_not_its_old_value(org, lab):  # noqa: F811
    from datetime import date

    cml = office(org, "CML")
    mk = lambda d, v, state: DailySnapshot.objects.create(  # noqa: E731
        organization=org, office=cml, day=d, value=D(v), has_state=state
    )
    mk(date(2026, 11, 10), "500", True)
    mk(date(2026, 11, 30), "0", True)  # really empty at the month end
    mk(date(2026, 11, 20), "0", False)  # a backfilled day that carries no state: ignored
    series = selectors.trend([cml], date(2026, 12, 23))
    assert next(m for m in series if m["month"] == "2026-11")["value"] == 0


def test_the_trend_adds_the_days_of_a_month_and_takes_the_value_of_its_last_real_day(org, lab):  # noqa: F811
    """7.1: figures on known days: receipts and issues (BDT, D-BR-057) add up per month; value: last real day."""
    from datetime import date

    cml, lkm = office(org, "CML"), office(org, "LKM")

    def mk(store, d, value, rec, iss, state=True):
        DailySnapshot.objects.create(
            organization=org,
            office=store,
            day=d,
            value=D(value),
            receipts_value=D(rec),
            issues_value=D(iss),
            has_state=state,
        )

    mk(cml, date(2026, 10, 5), "100", "10", "0")
    mk(cml, date(2026, 10, 28), "130", "5", "2")  # the last real day of October for CML
    mk(cml, date(2026, 10, 30), "999", "0", "1", state=False)  # no state: adds its issue but not its value
    mk(lkm, date(2026, 10, 31), "40", "0", "4")
    mk(cml, date(2026, 11, 2), "150", "20", "3")
    series = {m["month"]: m for m in selectors.trend([cml, lkm], date(2026, 12, 23))}
    assert (series["2026-10"]["receipts"], series["2026-10"]["issues"]) == (D(15), D(7))
    assert series["2026-10"]["value"] == D(170)  # 130 (CML, 28 Oct) + 40 (LKM, 31 Oct)
    assert (series["2026-11"]["receipts"], series["2026-11"]["issues"], series["2026-11"]["value"]) == (20, 3, 150)
    assert list(series) == sorted(series)  # oldest month first


def test_most_used_adds_the_issues_of_an_item_and_ranks_by_quantity(org, lab):  # noqa: F811
    """7.1: figures from real ledger lines: two issues of one item add up, a receipt and a transfer are not issues."""
    lkm = lab.lkm
    lkm.receive(100)
    lkm.issue(30)
    lkm.issue(12)
    rows = selectors.most_used([office(org, "LKM")], timezone.localdate())
    assert [(r["item_code"], r["qty"]) for r in rows] == [(lkm.item.code, D(42))]
    assert selectors.most_used([office(org, "CML")], timezone.localdate()) == []  # another store's issues are not here
    assert rows[0]["link"]


def test_a_reversed_issue_is_netted_out_of_the_snapshot_and_of_most_used(org, lab):  # noqa: F811
    """7.1 N3 / D-BR-057: the original issue and its reversal both vanish from the issues of the day and the ranking."""
    from apps.inventory.services.posting import reverse_transaction

    lkm = lab.lkm
    lkm.receive(100)
    lkm.issue(10)
    gone = lkm.issue(30)
    reverse_transaction(gone.transaction, lab.admin, "wrong store")
    today = timezone.localdate()
    row = services.snapshot_office(office(org, "LKM"), today)
    assert row.issues_qty == D(10) and row.receipts_qty == D(600)  # the lab holds 500 before the 100
    assert [(r["qty"]) for r in selectors.most_used([office(org, "LKM")], today)] == [D(10)]


def test_a_backfilled_day_without_state_is_marked_so(org, lab):  # noqa: F811
    stocked(lab)
    services.backfill(2)  # with last month: on the 1st this month has no past day yet
    assert (
        DailySnapshot.objects.filter(has_state=False).exists() and DailySnapshot.objects.filter(has_state=True).exists()
    )
    full = DailySnapshot.objects.filter(has_state=True).count()
    assert services.backfill(2, force=True) > 0 and DailySnapshot.objects.filter(has_state=True).count() == full


def test_every_store_with_a_warehouse_gets_a_snapshot_whatever_its_status(org, lab):  # noqa: F811
    stocked(lab)
    n = services.snapshot_all(timezone.localdate())
    assert n == Office.objects.filter(organization=org, warehouse__isnull=False).count()


def test_the_pending_card_names_what_waits_and_links_to_it(org, lab):  # noqa: F811
    """A real waiting document through the real inbox: a made-up row hid a renamed field (Chrome walk 6)."""
    order = lab.order(lab.request(200), 200).json()
    lab.leave(order["id"], "sk_lkm")
    lab.arrive(order["id"], "sk_cml", 180, "পথে হারিয়েছে")
    pending = selectors.pending_tasks(lab.aen, org)
    assert pending["count"] == 1 and pending["link"] == "/br/approvals"
    item = pending["items"][0]
    assert set(item) == {"title_bn", "title_en", "detail_bn", "detail_en", "link"} and item["link"].startswith(
        "/br/approvals?id="
    )
    assert item["title_bn"] and item["detail_bn"]


def test_failed_sign_ins_count_the_login_errors(org, lab):  # noqa: F811
    from core.audit.models import LoginEvent

    now = timezone.now()
    before = selectors.admin_widgets(lab.admin, org)["failed_logins"]
    mine = {"user": lab.aen, "username_attempted": "aen", "at": now}
    LoginEvent.objects.create(event_type="LOGIN_ERROR", event_id="e-1", **mine)
    LoginEvent.objects.create(event_type="LOGIN", event_id="e-2", **mine)  # not an error
    LoginEvent.objects.create(event_type="LOGIN_ERROR", event_id="e-3", user=lab.aen, at=now - timedelta(days=2))
    LoginEvent.objects.create(event_type="LOGIN_ERROR", event_id="e-4", username_attempted="x", at=now)
    assert selectors.admin_widgets(lab.admin, org)["failed_logins"] == before + 1  # last 24 hours, known people only
    assert selectors.admin_widgets(lab.admin, org)["failed_logins_unknown"] >= 1  # the unknown name is counted apart
    assert selectors.admin_widgets(lab.aen, org)["failed_logins"] is None  # no right to the login history


def test_the_audit_tail_needs_the_audit_permission(org, lab):  # noqa: F811
    assert selectors.admin_widgets(lab.aen, org)["audit_tail"] == []  # an AEN does not hold audit.log.view


def test_the_audit_tail_is_narrowed_by_org_unit_like_the_log_screen(org, lab):  # noqa: F811
    """7.1 S2 / D-BR-068: a holder of `audit.log.view` over one sub-division sees only their people's actions."""
    from apps.br_org.tests.test_api import office as unit_office
    from apps.br_org.tests.test_scope import give, person
    from core.rbac import services as rbac_services

    stocked(lab)
    user = person("audit-da")
    role = rbac_services.create_role(
        None, org,
        {"code": "AUD-DA", "name_en": "a", "permissions": ["audit.log.view"],
         "default_scope_type": "ORG_UNIT", "default_org_unit": unit_office(org, "SUBDIV-DA").org_unit_id},
    )  # fmt: skip
    give(user, org, role)
    assert selectors.admin_widgets(lab.admin, org)["audit_tail"]  # the admin sees the latest rows
    assert (
        selectors.admin_widgets(user, org)["audit_tail"] == []
    )  # nobody of Dhaka acted: nothing from Cumilla or Lakshmipur


def test_narrowing_to_one_store_puts_that_store_in_the_report_links(org, lab):  # noqa: F811
    stocked(lab)
    one = selectors.dashboard(lab.aen, org, "SUBDIV", ["SSAE/WAY-LKM"])
    assert all(k["link"].endswith("&office=SSAE/WAY-LKM") for k in one["kpis"] if k["link"].startswith("/br/reports"))
    assert not any("&office=" in k["link"] for k in selectors.dashboard(lab.aen, org, "SUBDIV", [])["kpis"])


def test_several_chosen_stores_go_into_the_report_links_and_the_report_reads_them(org, lab):  # noqa: F811
    from apps.br_reports.services_catalogue import params_from

    keys = [o["key"] for o in selectors.dashboard(lab.aen, org, "SUBDIV", [])["offices"]]
    assert len(keys) > 1
    link = next(
        k["link"] for k in selectors.dashboard(lab.aen, org, "SUBDIV", keys)["kpis"] if k["link"].startswith("/br/rep")
    )
    office = link.split("&office=")[1]
    assert sorted(office.split(",")) == sorted(keys) == sorted(params_from({"office": office}).offices)


def test_the_hq_groups_have_unique_keys_and_english_names(org, lab):  # noqa: F811
    stocked(lab)
    hq = send(client_for(holder(org, "ADG-INFRA-HQ"), org), "get", "/dashboard/HQ/").json()
    keys = [d["code"] for d in hq["by_den"]]
    assert len(keys) == len(set(keys)) and all(d["name_en"] for d in hq["by_den"])
    assert len({d["den"] for d in hq["returns_by_den"]}) == len(hq["returns_by_den"])


def test_a_rebuild_keeps_the_real_state_of_a_nightly_day_and_refreshes_its_movements(org, lab):  # noqa: F811
    stocked(lab)
    day = timezone.localdate() - timedelta(days=3)
    services.snapshot_office(office(org, "LKM"), day)  # a nightly row with a real state
    DailySnapshot.objects.filter(office=office(org, "LKM"), day=day).update(
        items=7, value=D("123.00")
    )  # its real state
    services.backfill(1, force=True)
    again = DailySnapshot.objects.get(office=office(org, "LKM"), day=day)
    assert again.has_state and again.items == 7 and again.value == D("123.00")


def test_the_nightly_job_fills_a_missed_day_and_survives_one_bad_store(org, lab, monkeypatch):  # noqa: F811
    stocked(lab)
    today = timezone.localdate()
    services.snapshot_all(today - timedelta(days=1))
    DailySnapshot.objects.filter(day=today - timedelta(days=2)).delete()  # a missed run
    real = services.snapshot_office

    def flaky(o, d, **kw):
        if o.key == "SSAE/WAY-CML":
            raise RuntimeError("boom")
        return real(o, d, **kw)

    monkeypatch.setattr(services, "snapshot_office", flaky)
    n = services.snapshot_all(today - timedelta(days=1))
    assert n == Office.objects.filter(organization=org, warehouse__isnull=False).count() - 1
    assert DailySnapshot.objects.filter(office=office(org, "LKM"), day=today - timedelta(days=2)).exists()


def test_a_nul_byte_or_a_long_offices_list_does_not_break_the_endpoint(org, lab):  # noqa: F811
    assert send(lab.c["aen"], "get", "/dashboard/SUBDIV/?offices=SSAE/WAY-LKM%00x").status_code == 200
    many = ",".join(f"K{i}" for i in range(500))
    assert send(lab.c["aen"], "get", f"/dashboard/SUBDIV/?offices={many}").status_code == 200


def test_the_reorder_link_is_sent_and_narrowed_with_the_store(org, lab):  # noqa: F811
    stocked(lab)
    one = selectors.dashboard(lab.aen, org, "SUBDIV", ["SSAE/WAY-LKM"])
    assert one["reorder_link"] == "/br/reports?open=reorder_out_of_stock&office=SSAE/WAY-LKM"
    assert selectors.dashboard(lab.aen, org, "SUBDIV", [])["reorder_link"] == "/br/reports?open=reorder_out_of_stock"


def test_a_posting_or_a_return_change_drops_the_cached_dashboard(org, lab):  # noqa: F811
    stocked(lab)
    services.snapshot_all(timezone.localdate() - timedelta(days=1))
    first = selectors.dashboard(lab.aen, org, "SUBDIV", [])
    DailySnapshot.objects.all().delete()
    assert selectors.dashboard(lab.aen, org, "SUBDIV", []) == first  # cached
    selectors.bump(org.pk)  # what a posting, an approval or a return change does (D-BR-048 (17))
    assert selectors.dashboard(lab.aen, org, "SUBDIV", [])["trend"] != first["trend"]


@pytest.mark.setting("br.value.grade_factor")
def test_the_master_setting_rules_the_grade_factor_and_the_grade_is_the_fallback(org, lab):  # noqa: F811
    from types import SimpleNamespace as NS

    from apps.br_store.selectors_stock import grade_factor
    from core.settings_registry import selectors as settings_selectors
    from core.settings_registry import services as settings_services

    settings_services.set_value(lab.admin, "br.value.grade_factor", '{"SH": 0.5}', organization=org)
    settings_selectors.bump_version()
    assert grade_factor(org, NS(code="SH", value_factor=D("0.9"))) == D("0.5")
    assert grade_factor(org, NS(code="US", value_factor=D("0.2"))) == D("0.2")  # not named: the grade's own


def test_a_most_used_row_opens_the_item_report_for_the_same_twelve_months(org, lab, monkeypatch):  # noqa: F811
    from datetime import date
    from unittest import mock

    rows = [{"item__code": "PW-1", "item__name_bn": "ক", "item__name_en": "A", "q": D("-5")}]
    chain = mock.MagicMock()
    query = chain.filter.return_value.values.return_value.annotate.return_value.order_by.return_value
    query.__getitem__.return_value = rows
    monkeypatch.setattr(selectors, "InventoryMovement", mock.MagicMock(objects=chain))
    office = found(Office.objects.filter(warehouse__isnull=False).first())
    out = selectors.most_used([office], date(2026, 12, 24))
    assert out[0]["qty"] == D("5")
    assert "q=PW-1" in out[0]["link"] and "from=" in out[0]["link"] and "to=2026-12-24" in out[0]["link"]


def test_a_store_with_no_office_above_it_is_counted_as_unassigned_so_the_parts_add_up(org, lab):  # noqa: F811
    from unittest import mock

    rows = [{"office": "SSAE/WAY-LKM", "value": D(100)}, {"office": "SSAE/WAY-CML", "value": D(50)}]
    real = selectors._ancestor
    with mock.patch.object(
        selectors,
        "_ancestor",
        side_effect=lambda o, level, everyone: None if o.key.endswith("CML") else real(o, level, everyone),
    ):
        parts = selectors.value_by_level(rows, org, "DIV")
    assert sum(p["value"] for p in parts) == D(150)
    assert parts[-1]["code"] == "" and parts[-1]["value"] == D(50)


def test_the_stores_table_carries_the_month_end_values_for_its_sparkline(org, lab):  # noqa: F811
    from datetime import date

    from apps.br_dash.models import DailySnapshot
    from apps.br_org.models import Office

    store = Office.objects.get(organization=org, key="SSAE/WAY-CML")
    for day, value in ((date(2026, 10, 3), 5), (date(2026, 10, 28), 8), (date(2026, 11, 30), 12)):
        DailySnapshot.objects.create(organization=org, office=store, day=day, value=D(value))
    sparks = selectors.store_sparks([store], date(2026, 12, 24))
    assert sparks["SSAE/WAY-CML"] == [8.0, 12.0]  # the last snapshot of each month, oldest first
    table = selectors.ssae_table([], [store], date(2026, 12, 24))
    assert table[0]["spark"] == [8.0, 12.0]


def test_a_dashboard_costs_a_bounded_number_of_queries_not_one_per_row(org, lab):  # noqa: F811
    """7.1 S7 / D-BR-069: the stock view looks up scale and level in batches; the count must not grow with the rows."""
    from django.core.cache import cache
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    stocked(lab)

    def cost():
        cache.clear()
        with CaptureQueriesContext(connection) as ctx:
            assert send(lab.c["den"], "get", "/dashboard/DEN/").status_code == 200
        return len(ctx)

    few = cost()
    lab.made(300)  # more stock lines in the same stores
    more = cost()
    print("DASHBOARD QUERIES", few, more)
    assert more <= few + 3, (few, more)  # a few more rows add no queries per row


def test_a_revoked_permission_does_not_stay_visible_in_the_cached_dashboard(org, lab):  # noqa: F811
    """7.1 N8: the cache key carries the gating permissions, so a change shows at once, not after 2 minutes."""
    from unittest import mock

    cache.clear()
    run = lambda: selectors.dashboard(lab.aen, org, "SUBDIV", [])  # noqa: E731
    run()
    with mock.patch.object(selectors, "stock_view", wraps=selectors.stock_view) as spy:
        run()
        assert spy.call_count == 0  # the same permissions: served from the cache
        with mock.patch("core.rbac.selectors.has_permission", return_value=True):
            run()
        assert spy.call_count == 1  # other permissions: built again, not the old person's cached page


def test_the_trend_counts_today_before_the_nightly_run_and_only_once(org, lab):  # noqa: F811
    """Chrome walk 6: what was issued today was missing until the snapshot of 01:00 the next day."""
    store, today = lab.cml, timezone.localdate()
    store.post("RECEIPT", replace(store.line(10), unit_cost=D(25)))
    store.issue(4)
    here = [store.office]

    def month():
        return next(m for m in selectors.trend(here, today) if m["month"] == f"{today:%Y-%m}")

    before = month()
    assert before["receipts"] == D(250) and before["issues"] == services.day_movement(here, today)[3] > 0
    services.snapshot_office(store.office, today)  # a stored day is not added again
    after = month()
    assert (after["receipts"], after["issues"]) == (before["receipts"], before["issues"])
