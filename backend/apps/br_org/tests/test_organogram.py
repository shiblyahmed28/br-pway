"""1.2: the organogram v7 seed: 1 HQ, 2 zones, 10 DEN, 21 sub-division offices, 49 SSAE/WAY with warehouses."""

import json
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command

from apps.br_org import seeding, selectors, services
from apps.br_org.models import Office, OfficeLevel, OfficeStatus
from apps.br_org.seeds import load_organogram_file
from apps.br_org.selectors import descendants
from apps.warehouses.models import Warehouse
from core.organizations.models import Organization, OrgUnit

pytestmark = pytest.mark.django_db

DOCS_FILE = Path(__file__).resolve().parents[4] / "docs" / "data" / "organogram-v7.json"


@pytest.fixture
def seeded(seeded_output):
    """What the first `seed_br_demo` printed; the organogram itself is in the database (see conftest.py)."""
    return seeded_output


def count(level: str, **filters) -> int:
    return Office.objects.filter(level__code=level, **filters).count()


def test_counts_per_level(seeded):
    assert [count(c) for c in ("HQ", "ZONE", "DIV", "SUBDIV", "SSAEWAY")] == [1, 2, 10, 21, 49]
    assert Office.objects.count() == 83


def test_statuses(seeded):
    assert count("SSAEWAY", status=OfficeStatus.PROPOSED) == 4
    assert count("SSAEWAY", status=OfficeStatus.LIVE) == 45  # the demo tells a history, so its stores are live
    assert count("DIV", status=OfficeStatus.PROPOSED) == 1
    kamalapur = Office.objects.get(key="SSAE/WAY-DA")
    assert (kamalapur.place_en, kamalapur.name_en) == ("Kamalapur", "SSAE/WAY-Kamalapur")


def test_26_stores_in_the_west_and_23_in_the_east(seeded):
    under = {
        zone.key: sum(1 for o in descendants(zone) if o.level.is_store)
        for zone in Office.objects.filter(level__code="ZONE")
    }
    assert under == {"CE-W": 26, "CE-E": 23}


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
    cursor: Office | None = cml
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
        services.unit_code(o.key): (services.unit_code(o.parent.key) if o.parent else None)
        for o in Office.objects.select_related("parent")
    }
    unit_map = {u.code: (u.parent.code if u.parent else None) for u in OrgUnit.objects.select_related("parent")}
    assert office_map == unit_map


def test_station_codes_and_the_override_note(seeded):
    assert Office.objects.get(key="SSAE/WAY-TGI").station_code == "TGI"
    assert Office.objects.get(key="HQ").lat is not None
    spec = {
        s.key: s
        for s in services.parse_organogram(load_organogram_file(), {lv.code: lv for lv in OfficeLevel.objects.all()})
    }
    assert spec["SUBDIV-CGD"].note == "AEN code CHT"


def test_rerunning_creates_nothing_new(seeded, settings):
    settings.BR_DEMO_MODE = True
    before = (Office.objects.count(), OrgUnit.objects.count(), Warehouse.objects.count())
    out = StringIO()
    call_command("seed_br_demo", stdout=out)
    assert "seed organogram: created 0, already there 83" in out.getvalue()
    assert (Office.objects.count(), OrgUnit.objects.count(), Warehouse.objects.count()) == before


def test_the_first_run_says_what_it_made(seeded):
    assert "seed levels: created 5" in seeded
    assert "seed organogram: created 83" in seeded


def test_reset_removes_the_whole_organogram_and_a_second_seed_restores_it(seeded, settings):
    settings.BR_DEMO_MODE = True
    call_command("seed_br_demo", "--reset", stdout=StringIO())
    br = Organization.objects.get(code="BR")
    assert Office.objects.count() == 0
    assert OrgUnit.objects.filter(organization=br).count() == 0
    assert Warehouse.objects.filter(organization=br).count() == 0
    call_command("seed_br_demo", stdout=StringIO())
    assert Office.objects.count() == 83


def test_the_packaged_data_equals_docs_data():
    assert DOCS_FILE.exists(), "mount docs/ beside the backend (docker-compose.yml does)"
    assert json.loads(DOCS_FILE.read_text(encoding="utf-8")) == load_organogram_file()


def test_the_step_is_registered_after_levels():
    names = [s.name for s in seeding.steps()]
    assert names.index("levels") < names.index("organogram")
