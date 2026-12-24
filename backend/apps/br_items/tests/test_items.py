"""3.1: the BR masters, the item profile, allowed pools, reorder resolution, sanction scale and the crossing event."""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.br_items import selectors, services
from apps.br_items.models import ReorderCrossing, ReorderLevel
from apps.br_org.models import Office
from apps.inventory.models import ItemPool, StockGrade, StockPool
from apps.masterdata.models import UOM
from core.common.exceptions import NotFoundError, UnprocessableError, ValidationFailed

from .world import build_store

pytestmark = pytest.mark.django_db
D = Decimal


@pytest.fixture
def store(org):
    return build_store(org)


def test_the_masters_are_seeded_with_codes_names_and_the_ft_in_unit(org, store):
    pools = {p.code: p for p in StockPool.objects.for_org(org)}
    assert {"IMP", "SAR", "CON", "PET", "RLF"} <= set(pools)
    assert pools["IMP"].name_en == "Imprest Stock" and pools["RLF"].name_bn and pools["IMP"].color.startswith("#")
    # the mockup's stock categories (docs/mockup/theme.html DEMO.categories): colour and Bangla wording
    assert {c: pools[c].color for c in ("IMP", "SAR", "CON", "PET", "RLF")} == {
        "IMP": "#0F766E", "SAR": "#7C3AED", "CON": "#D97706", "PET": "#2563EB", "RLF": "#DC2626",
    }  # fmt: skip
    assert pools["IMP"].name_bn == "ইমপ্রেস স্টক" and pools["PET"].name_bn == "পেটি স্টক"
    assert {"NEW", "SH", "US"} <= {g.code for g in StockGrade.objects.for_org(org)}
    units = {u.code: u for u in UOM.objects.for_org(org)}
    assert units["FT"].display_format == "ft-in" and units["FT"].name_bn == "ফুট"
    for code in ("NOS", "SET", "DOZEN", "LITRE", "POUND", "GALLON", "CUFT"):
        assert code in units


def test_seeding_the_masters_twice_changes_nothing_and_keeps_an_admins_wording(org, store):
    StockPool.objects.for_org(org).filter(code="IMP").update(name_bn="আমার ইমপ্রেস্ট")
    assert services.ensure_masters(store.actor, org) == {"pools": 0, "grades": 0, "units": 0}
    assert StockPool.objects.for_org(org).get(code="IMP").name_bn == "আমার ইমপ্রেস্ট"


def test_a_profile_is_saved_with_its_allowed_pools_through_core(org, store):
    imp, sar = store.pool("IMP"), store.pool("SAR")
    profile = services.save_profile(
        store.actor, org, store.item.pk,
        {"gauge": "BG", "rail_section": "60R", "sanction_scale_default": D("500"), "legacy_names": ["ফসি প্লট"]},
        [imp.pk, sar.pk],
    )  # fmt: skip
    assert (profile.gauge, profile.rail_section, profile.sanction_scale_default) == ("BG", "60R", D("500"))
    assert set(ItemPool.objects.filter(item=store.item).values_list("pool__code", flat=True)) == {"IMP", "SAR"}
    again = services.save_profile(store.actor, org, store.item.pk, {"rail_section": "90A"})
    assert again.pk == profile.pk and again.gauge == "BG" and again.rail_section == "90A"


def test_a_negative_sanction_scale_is_refused(org, store):
    with pytest.raises(ValidationFailed):
        services.save_profile(store.actor, org, store.item.pk, {"sanction_scale_default": D("-1")})


def test_posting_into_a_pool_the_item_is_not_allowed_in_fails_with_a_bangla_and_english_message(org, store):
    services.save_profile(store.actor, org, store.item.pk, {}, [store.pool("IMP").pk])
    store.receive(5, "IMP")  # allowed
    with pytest.raises(UnprocessableError) as refused:
        store.receive(5, "CON")
    error = refused.value
    assert error.code == "pool_not_allowed" and "CON" in str(error)
    assert "CON" in str(error.message_bn) and error.message_bn != str(error)


def test_an_item_without_a_pool_list_may_go_in_any_pool(org, store):
    store.receive(1, "CON")
    store.receive(1, "RLF")


def test_reorder_level_resolution_is_office_then_default_then_none(org, store):
    imp = store.pool("IMP")
    other = Office.objects.get(organization=org, key="SSAE/WAY-LKM")
    assert services.reorder_level(store.item.pk, imp.pk, store.office.pk) is None
    services.save_reorder_level(store.actor, org, store.item.pk, imp.pk, None, D("20"))
    assert services.reorder_level(store.item.pk, imp.pk, store.office.pk) == D("20")  # the default
    services.save_reorder_level(store.actor, org, store.item.pk, imp.pk, store.office, D("8"))
    assert services.reorder_level(store.item.pk, imp.pk, store.office.pk) == D("8")  # the office wins
    assert services.reorder_level(store.item.pk, imp.pk, other.pk) == D("20")  # another office still has the default
    assert services.reorder_level(store.item.pk, store.pool("CON").pk, store.office.pk) is None  # per pool
    services.save_reorder_level(store.actor, org, store.item.pk, imp.pk, store.office, None)  # removed
    assert services.reorder_level(store.item.pk, imp.pk, store.office.pk) == D("20")


def test_sanction_scale_is_the_office_value_then_the_item_default(org, store):
    assert services.sanction_scale(store.item.pk, store.office.pk) is None
    services.save_profile(store.actor, org, store.item.pk, {"sanction_scale_default": D("100")})
    assert services.sanction_scale(store.item.pk, store.office.pk) == D("100")
    services.save_office_setting(store.actor, org, store.item.pk, store.office, {"sanction_scale": D("40")})
    assert services.sanction_scale(store.item.pk, store.office.pk) == D("40")
    other = Office.objects.get(organization=org, key="SSAE/WAY-LKM")
    assert services.sanction_scale(store.item.pk, other.pk) == D("100")
    services.save_office_setting(store.actor, org, store.item.pk, store.office, {"sanction_scale": None})
    assert services.sanction_scale(store.item.pk, store.office.pk) == D("100")


def test_the_reorder_pool_must_exist_and_be_this_organizations(org, store):
    import uuid

    with pytest.raises(NotFoundError):
        services.save_reorder_level(store.actor, org, store.item.pk, uuid.uuid4(), None, D("1"))


def crossings(monkeypatch):
    sent: list[dict] = []
    monkeypatch.setattr(services, "emit", lambda code, **kw: sent.append({"code": code, **kw}))
    return sent


def test_the_event_goes_out_once_per_crossing(org, store, monkeypatch, django_capture_on_commit_callbacks):
    sent = crossings(monkeypatch)
    imp = store.pool("IMP")
    services.save_reorder_level(store.actor, org, store.item.pk, imp.pk, None, D("10"))

    def run(action):
        with django_capture_on_commit_callbacks(execute=True):
            action()

    run(lambda: store.receive(20))
    assert sent == []  # above the level
    run(lambda: store.issue(15))  # 5 left: crossed down
    assert [s["code"] for s in sent] == ["br.stock.below_reorder"]
    assert sent[0]["office"].pk == store.office.pk and sent[0]["context"]["qty"].startswith("5")
    run(lambda: store.issue(1))  # still below: nothing new
    assert len(sent) == 1
    run(lambda: store.receive(20))  # back above: resets quietly
    assert len(sent) == 1 and not ReorderCrossing.objects.get(item=store.item, pool=imp).is_below
    run(lambda: store.issue(20))  # below again: a second crossing
    assert len(sent) == 2


def test_stock_below_the_level_in_another_pool_is_not_counted_with_this_one(
    org, store, monkeypatch, django_capture_on_commit_callbacks
):
    sent = crossings(monkeypatch)
    services.save_reorder_level(store.actor, org, store.item.pk, store.pool("IMP").pk, None, D("10"))
    with django_capture_on_commit_callbacks(execute=True):
        store.receive(50, "CON")
        store.receive(5, "IMP")
    assert [s["code"] for s in sent] == ["br.stock.below_reorder"]  # 5 < 10 in IMP, however much CON holds
    assert sent[0]["context"]["pool"] == str(store.pool("IMP").pk)


def test_without_a_level_nothing_is_tracked(org, store, monkeypatch, django_capture_on_commit_callbacks):
    sent = crossings(monkeypatch)
    with django_capture_on_commit_callbacks(execute=True):
        store.receive(5)
        store.issue(5)
    assert sent == [] and not ReorderCrossing.objects.exists()


def test_the_below_reorder_notification_reaches_the_store_people(org, store, django_capture_on_commit_callbacks):
    from apps.br_comms.models import Delivery

    services.save_reorder_level(store.actor, org, store.item.pk, store.pool("IMP").pk, None, D("10"))
    with django_capture_on_commit_callbacks(execute=True):
        store.receive(3)
    assert Delivery.objects.filter(event_code="br.stock.below_reorder", ref_type="item").exists()


def test_the_selectors_pick_the_right_row(org, store):
    services.save_reorder_level(store.actor, org, store.item.pk, store.pool("IMP").pk, None, D("7"))
    assert selectors.reorder_level(store.item.pk, store.pool("IMP").pk, None) == D("7")


def test_the_morning_re_check_sends_a_crossing_that_the_after_commit_check_missed(org, store, monkeypatch):
    """3.1: the after-commit check only logs when it fails; the daily job finds the line below its level, once."""
    sent = crossings(monkeypatch)
    imp = store.pool("IMP")
    services.save_reorder_level(store.actor, org, store.item.pk, imp.pk, None, D("10"))
    store.receive(5)  # no on-commit callbacks run here: the handler "missed" it
    assert sent == []
    assert services.recheck_all() == 1
    assert [s["code"] for s in sent] == ["br.stock.below_reorder"]
    assert services.recheck_all() == 0  # the side is remembered: no second event
    assert len(sent) == 1


def _sheet(rows):
    import io

    from openpyxl import Workbook

    from apps.br_items import services_import

    book = Workbook()
    sheet = book.active
    sheet.append(list(services_import.HEAD))
    for r in rows:
        sheet.append(r)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def test_items_come_from_excel_with_the_br_columns_all_or_nothing(org, store):
    """3.3 / D-BR-058: pools, group and the default reorder level from the sheet; a bad row stops the file."""
    from apps.br_items import services_import
    from apps.masterdata.models import Item

    good = [
        ["নতুন বোল্ট", "New bolt", "NOS", "MISC", "IMP;CON", "NA", "", 40],
        ["নতুন নাট", "", "", "", "", "", "", ""],  # blank pool: Imprest; blank unit and group: NOS, MISC
    ]
    before = Item.objects.count()
    bad = services_import.import_xlsx(store.actor, org, _sheet([*good, ["", "", "NOS", "MISC", "IMP", "", "", ""]]))
    assert bad["saved"] is False and bad["errors"] == [{"row": 4, "field": "name_bn", "code": "name_bn"}]
    assert Item.objects.count() == before  # nothing was made
    wrong_pool = services_import.import_xlsx(store.actor, org, _sheet([["ক", "", "NOS", "MISC", "NOPE", "", "", ""]]))
    assert wrong_pool["errors"][0]["code"] == "pools"
    checked = services_import.import_xlsx(store.actor, org, _sheet(good), save=False)
    assert checked["errors"] == [] and checked["saved"] is False and Item.objects.count() == before
    done = services_import.import_xlsx(store.actor, org, _sheet(good))
    assert done["saved"] is True and done["created"] == 2 and Item.objects.count() == before + 2
    bolt = Item.objects.get(name_bn="নতুন বোল্ট")
    assert ReorderLevel.objects.filter(item=bolt, office__isnull=True).count() == 2  # IMP and CON
    again = services_import.import_xlsx(store.actor, org, _sheet([good[0]]))
    assert again["saved"] is False and again["errors"][0]["code"] == "similar_item"


def test_the_excel_import_reads_the_sanction_column_and_still_takes_the_old_template(org, store):
    """6.2 / D-BR-071: the sanctioned stock for the B.R.E/1730 comes in with the items; a bad figure stops the file."""
    import io

    from openpyxl import Workbook

    from apps.br_items import services_import
    from apps.br_items.models import BrItemProfile
    from apps.masterdata.models import Item

    def sheet(head, rows):
        book = Workbook()
        ws = book.active
        ws.append(list(head))
        for r in rows:
            ws.append(r)
        out = io.BytesIO()
        book.save(out)
        return out.getvalue()

    new = services_import.import_xlsx(
        store.actor, org, sheet(services_import.HEAD, [["স্যাঙ্কশন বোল্ট", "", "NOS", "MISC", "IMP", "", "", 10, 250]])
    )
    assert new["saved"] and new["created"] == 1
    item = Item.objects.get(name_bn="স্যাঙ্কশন বোল্ট")
    assert BrItemProfile.objects.get(item=item).sanction_scale_default == D("250")
    bad = services_import.import_xlsx(
        store.actor, org, sheet(services_import.HEAD, [["ভুল", "", "NOS", "MISC", "IMP", "", "", "", "-5"]])
    )
    assert not bad["saved"] and bad["errors"][0]["field"] == "sanction_scale"
    old = services_import.import_xlsx(
        store.actor, org, sheet(services_import.OLD_HEAD, [["পুরনো টেমপ্লেট", "", "NOS", "MISC", "IMP", "", "", 5]])
    )
    assert old["saved"] and BrItemProfile.objects.get(item__name_bn="পুরনো টেমপ্লেট").sanction_scale_default is None


def test_the_group_can_change_any_time_but_the_unit_only_before_the_item_has_stock(org, store):
    """3.3 / D-BR-074: reclassify. The lock on the unit is core's (`locked_after_movements`)."""
    from apps.br_items import selectors as item_selectors
    from apps.br_items import services_master
    from core.common.exceptions import ValidationFailed

    item = store.item
    changed = services_master.reclassify(store.actor, org, item, {"group_code": "FISH", "unit_code": "SET"})
    assert changed.category.code == "PW-FISH" and changed.base_uom.code == "SET"
    assert item_selectors.master_rows(org, [changed])[0]["group"] == "FISH"
    changed = services_master.reclassify(store.actor, org, changed, {"unit_code": "NOS"})  # back: the stock is in NOS
    store.receive(10)  # now the item has stock
    again = services_master.reclassify(store.actor, org, changed, {"group_code": "RAIL"})
    assert again.category.code == "PW-RAIL"  # the group is a label: it may change
    with pytest.raises(Exception) as locked:  # the unit is not
        services_master.reclassify(store.actor, org, again, {"unit_code": "SET"})
    assert "locked_after_movements" in str(getattr(locked.value, "code", locked.value))
    for bad in ({"group_code": "NOPE"}, {"unit_code": "NOPE"}):
        with pytest.raises(ValidationFailed):
            services_master.reclassify(store.actor, org, again, bad)
