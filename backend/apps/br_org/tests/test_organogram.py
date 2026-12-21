"""1.2: the organogram v7 seed: 1 HQ, 2 zones, 10 DEN, 21 sub-division offices, 49 SSAE/WAY with warehouses."""

import copy
import json
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.br_org import seeding, selectors, services
from apps.br_org.models import Office, OfficeLevel, OfficeStatus
from apps.br_org.seeds import load_organogram_file
from apps.warehouses.models import Warehouse
from core.organizations.models import Organization, OrgUnit

pytestmark = pytest.mark.django_db

DOCS_FILE = Path(__file__).resolve().parents[4] / "docs" / "data" / "organogram-v7.json"


@pytest.fixture
def seeded(settings):
    settings.BR_DEMO_MODE = True
    out = StringIO()
    call_command("seed_br_demo", stdout=out)
    return out.getvalue()


def count(level: str, **filters) -> int:
    return Office.objects.filter(level__code=level, **filters).count()


def test_counts_per_level(seeded):
    assert [count(c) for c in ("HQ", "ZONE", "DIV", "SUBDIV", "SSAEWAY")] == [1, 2, 10, 21, 49]
    assert Office.objects.count() == 83


def test_statuses(seeded):
    assert count("SSAEWAY", status=OfficeStatus.PROPOSED) == 4
    assert count("SSAEWAY", status=OfficeStatus.PILOTED) == 1
    assert count("SSAEWAY", status=OfficeStatus.ACTIVE) == 44
    assert count("DIV", status=OfficeStatus.PROPOSED) == 1
    piloted = Office.objects.get(status=OfficeStatus.PILOTED)
    assert piloted.key == "SSAE/WAY-DA" and piloted.name_en == "Kamalapur"


def test_every_store_has_a_warehouse_and_nothing_else_does(seeded):
    stores = Office.objects.filter(level__code="SSAEWAY")
    assert stores.filter(warehouse__isnull=False).count() == 49
    assert Office.objects.exclude(level__code="SSAEWAY").filter(warehouse__isnull=False).count() == 0
    br = Organization.objects.get(code="BR")
    assert Warehouse.objects.filter(organization=br).count() == 49
    assert OrgUnit.objects.filter(organization=br).count() == 83


def test_keys_are_unique_and_codes_that_repeat_get_a_level_prefix(seeded):
    keys = list(Office.objects.values_list("key", flat=True))
    assert len(keys) == len(set(keys))
    assert {"SSAE/WAY-DA", "SUBDIV-DA", "DEN1-DA", "DEN2-DA", "DEN3-DA"} <= set(keys)
    assert {"SSAE/WAY-CTG", "SSAE/WAY-CGD", "SUBDIV-CGD", "DEN-LMH", "CE-E", "CE-W", "HQ"} <= set(keys)


def test_the_hierarchy_is_right(seeded):
    cml = Office.objects.get(key="SSAE/WAY-CML")
    chain = []
    cursor = cml
    while cursor is not None:
        chain.append(cursor.level.code)
        cursor = cursor.parent
    assert chain == ["SSAEWAY", "SUBDIV", "DIV", "ZONE", "HQ"]
    hq = Office.objects.get(key="HQ")
    assert {o.key for o in selectors.descendants(hq)} == set(
        Office.objects.exclude(key="HQ").values_list("key", flat=True)
    )


def test_the_org_unit_tree_matches(seeded):
    office_map = {
        services.unit_code(o.key): (services.unit_code(o.parent.key) if o.parent_id else None)
        for o in Office.objects.select_related("parent")
    }
    unit_map = {u.code: (u.parent.code if u.parent_id else None) for u in OrgUnit.objects.select_related("parent")}
    assert office_map == unit_map


def test_station_codes_and_the_override_note(seeded):
    assert Office.objects.get(key="SSAE/WAY-TGI").station_code == "TGI"
    assert Office.objects.get(key="HQ").lat is not None
    spec = {
        s.key: s
        for s in services.parse_organogram(load_organogram_file(), {lv.code: lv for lv in OfficeLevel.objects.all()})
    }
    assert spec["SUBDIV-CGD"].note == "AEN code CHT"


def test_rerunning_creates_nothing_new(seeded):
    before = (Office.objects.count(), OrgUnit.objects.count(), Warehouse.objects.count())
    out = StringIO()
    call_command("seed_br_demo", stdout=out)
    assert "seed organogram: created 0, already there 83" in out.getvalue()
    assert (Office.objects.count(), OrgUnit.objects.count(), Warehouse.objects.count()) == before


def test_the_first_run_says_what_it_made(seeded):
    assert "seed levels: created 5" in seeded
    assert "seed organogram: created 83" in seeded


def test_reset_removes_the_whole_organogram_and_a_second_seed_restores_it(seeded):
    call_command("seed_br_demo", "--reset", stdout=StringIO())
    br = Organization.objects.get(code="BR")
    assert Office.objects.count() == 0
    assert OrgUnit.objects.filter(organization=br).count() == 0
    assert Warehouse.objects.filter(organization=br).count() == 0
    call_command("seed_br_demo", stdout=StringIO())
    assert Office.objects.count() == 83


# ---- the loader and import_offices
@pytest.fixture
def levels_ready():
    services.apply_br_defaults()
    call_command("seed_br_demo", "--only", "levels", stdout=StringIO())


def tiny(**store):
    base = {
        "hq": {"code": "HQ", "en": "HQ", "bn": "সদর"},
        "zones": [{"code": "CE-E", "en": "East", "bn": "পূর্ব", "dens": [{
            "code": "DEN1-AA", "en": "DEN 1", "bn": "ডিইএন", "station": "AA", "proposed": False,
            "subs": [{"code": "AA", "en": "Sub", "bn": "উপ", "station": "AA", "proposed": False,
                      "ssae": [{"code": "AA", "en": "Store A", "bn": "স্টোর", "status": "E", "station": "AA",
                                **store}]}],
        }]}],
    }  # fmt: skip
    return base


def test_a_clash_fails_loudly_before_anything_is_written(levels_ready):
    data = tiny()
    data["zones"][0]["dens"][0]["subs"][0]["ssae"].append(
        {"code": "AA", "en": "Other", "bn": "অন্য", "status": "E", "station": "AA"}
    )
    with pytest.raises(services.OrganogramError, match="SSAE/WAY-AA"):
        services.import_organogram(data)
    assert Office.objects.count() == 0


def test_a_bad_den_code_is_refused(levels_ready):
    data = tiny()
    data["zones"][0]["dens"][0]["code"] = "BOSS-AA"
    with pytest.raises(services.OrganogramError):
        services.import_organogram(data)


def test_missing_levels_are_explained():
    services.apply_br_defaults()
    with pytest.raises(services.OrganogramError, match="levels"):
        services.import_organogram(tiny())


def test_later_edits_update_and_move_existing_offices(levels_ready):
    services.import_organogram(tiny())
    edited = copy.deepcopy(tiny())
    store = edited["zones"][0]["dens"][0]["subs"][0]["ssae"][0]
    store.update(en="Store A (renamed)", status="L", station="ZZ")
    edited["zones"][0]["dens"][0]["subs"].append(
        {"code": "BB", "en": "Sub B", "bn": "উপ বি", "station": "BB", "proposed": True, "ssae": []}
    )
    report = services.import_organogram(edited)
    assert (report.created, report.updated) == (1, 1)  # the new sub-division; the renamed store
    store_office = Office.objects.get(key="SSAE/WAY-AA")
    assert (store_office.name_en, store_office.status, store_office.station_code) == (
        "Store A (renamed)",
        OfficeStatus.PILOTED,
        "ZZ",
    )
    assert (
        store_office.org_unit.name_en == "Store A (renamed)" and store_office.warehouse.name_en == "Store A (renamed)"
    )
    # a store moved to the new sub-division in the file
    moved = copy.deepcopy(edited)
    subs = moved["zones"][0]["dens"][0]["subs"]
    subs[1]["ssae"] = [subs[0]["ssae"].pop()]
    services.import_organogram(moved)
    assert Office.objects.get(key="SSAE/WAY-AA").parent.key == "SUBDIV-BB"
    assert Office.objects.get(key="SSAE/WAY-AA").org_unit.parent.code == "SUBDIV-BB"  # the core unit moved too


def test_import_offices_command_and_dry_run(levels_ready, tmp_path):
    path = tmp_path / "x.json"
    path.write_text(json.dumps(tiny()), encoding="utf-8")
    out = StringIO()
    call_command("import_offices", "--file", str(path), "--dry-run", stdout=out)
    assert "5 created" in out.getvalue() and "dry run" in out.getvalue()
    assert Office.objects.count() == 0
    call_command("import_offices", "--file", str(path), stdout=out)
    assert Office.objects.count() == 5
    again = StringIO()
    call_command("import_offices", "--file", str(path), stdout=again)
    assert "0 created, 0 updated, 5 unchanged" in again.getvalue()


def test_import_offices_reports_bad_input(levels_ready, tmp_path):
    with pytest.raises(CommandError, match="Cannot read"):
        call_command("import_offices", "--file", str(tmp_path / "missing.json"), stdout=StringIO())
    bad = tmp_path / "bad.json"
    bad.write_text('{"hq": {}}', encoding="utf-8")
    with pytest.raises(CommandError, match="Not loaded"):
        call_command("import_offices", "--file", str(bad), stdout=StringIO())


def test_the_packaged_data_equals_docs_data():
    if not DOCS_FILE.is_file():
        pytest.skip("docs are not mounted in this environment")
    assert json.loads(DOCS_FILE.read_text(encoding="utf-8")) == load_organogram_file()


def test_the_step_is_registered_after_levels():
    names = [s.name for s in seeding.steps()]
    assert names.index("levels") < names.index("organogram")
