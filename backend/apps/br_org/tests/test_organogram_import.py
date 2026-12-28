"""1.2: the organogram loader and `import_offices` on an empty database (the seeded-database tests are in
test_organogram.py; they share a module-wide seed, so these live in their own module)."""

import copy
import json
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.br_org import services
from apps.br_org.models import Office, OfficeStatus
from apps.br_org.tests.found import found

pytestmark = pytest.mark.django_db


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
        "SSAE/WAY-Store A (renamed)",
        OfficeStatus.PREPARING,  # a file never changes the state: that is the Admin's work
        "ZZ",
    )
    assert (
        store_office.org_unit.name_en == "SSAE/WAY-Store A (renamed)"
        and found(store_office.warehouse).name_en == "SSAE/WAY-Store A (renamed)"
    )
    # a store moved to the new sub-division in the file
    moved = copy.deepcopy(edited)
    subs = moved["zones"][0]["dens"][0]["subs"]
    subs[1]["ssae"] = [subs[0]["ssae"].pop()]
    services.import_organogram(moved)
    assert found(Office.objects.get(key="SSAE/WAY-AA").parent).key == "SUBDIV-BB"
    assert found(Office.objects.get(key="SSAE/WAY-AA").org_unit.parent).code == "SUBDIV-BB"  # the core unit moved too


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


def test_the_import_refreshes_the_scopes_once_and_leaves_nothing_to_refresh(levels_ready, monkeypatch):
    call_command("seed_br_demo", "--only", "role_templates", stdout=StringIO())
    calls = []
    refresh = services.on_office_tree_changed
    monkeypatch.setattr(services, "on_office_tree_changed", lambda org: calls.append(refresh(org)))
    services.import_organogram(tiny())
    assert len(calls) == 1
    assert refresh(services.br_organization()) == 0  # every scope already follows the finished tree
