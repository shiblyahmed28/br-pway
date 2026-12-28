"""12.3: a store is always shown as the name format says, and one function makes the name."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from apps.br_org import naming, services
from apps.br_org.models import Office, OfficeLevel, OfficeStatus
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import as_, get, send
from core.rbac.models import Role
from core.settings_registry import services as settings_services

pytestmark = pytest.mark.django_db
FORMAT = "br.store.name_format"


@pytest.fixture
def rajbari(org):
    return Office.objects.get(key="SSAE/WAY-RB")


def test_a_store_is_shown_with_the_prefix_and_other_offices_by_their_own_name(org):
    store, sub = OfficeLevel.objects.get(code="SSAEWAY"), OfficeLevel.objects.get(code="SUBDIV")
    assert naming.shown_name(store, "রাজবাড়ী", org) == "SSAE/WAY-রাজবাড়ী"
    assert naming.shown_name(sub, "রাজবাড়ী", org) == "রাজবাড়ী"


def test_the_office_its_unit_its_warehouse_and_its_roles_carry_the_same_name(rajbari):
    assert (rajbari.place_bn, rajbari.name_bn) == ("রাজবাড়ী", "SSAE/WAY-রাজবাড়ী")
    assert rajbari.org_unit.name_bn == found(rajbari.warehouse).name_bn == rajbari.name_bn
    assert Role.objects.get(code="SK-RB").name_en == "Store Keeper, SSAE/WAY-Rajbari"


@pytest.mark.setting("br.store.name_format")
def test_the_admin_changes_the_format_and_every_store_follows(org, rajbari):
    settings_services.set_value(None, FORMAT, "স্টোর {name}", organization=org, reason="x")
    rajbari.refresh_from_db()
    assert rajbari.name_bn == "স্টোর রাজবাড়ী" and rajbari.place_bn == "রাজবাড়ী"
    assert found(rajbari.warehouse).name_bn == rajbari.org_unit.name_bn == "স্টোর রাজবাড়ী"
    assert Role.objects.get(code="SK-RB").name_bn.endswith(", স্টোর রাজবাড়ী")
    stores = Office.objects.filter(level__is_store=True)
    assert all(o.name_bn == f"স্টোর {o.place_bn}" for o in stores)
    settings_services.set_value(None, FORMAT, None, organization=org, reason="back to the usual one")
    rajbari.refresh_from_db()
    assert rajbari.name_bn == "SSAE/WAY-রাজবাড়ী"


def test_typing_a_new_place_makes_the_name_again(rajbari):
    office = services.update_office(rajbari, name_bn="নতুন জায়গা", name_en="New place")
    assert (office.place_en, office.name_en) == ("New place", "SSAE/WAY-New place")
    office = Office.objects.get(pk=office.pk)
    assert found(office.warehouse).name_bn == "SSAE/WAY-নতুন জায়গা"


def names_in(value, key=""):
    """Every text in an answer, with the key it stands under."""
    if isinstance(value, dict):
        for k, v in value.items():
            yield from names_in(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from names_in(v, key)
    elif isinstance(value, str):
        yield key, value


# The Admin edits the place itself, so the office form gets it under these two names and nowhere else.
PLACE_KEYS = {"place_bn", "place_en"}


def lists():
    """Every address of the BR API that needs nothing filled in, and the ones a person opens first of the others."""
    from django.urls import get_resolver

    found_paths = []

    def walk(patterns, prefix):
        for entry in patterns:
            path = prefix + str(entry.pattern)
            if hasattr(entry, "url_patterns"):
                walk(entry.url_patterns, path)
            elif path.startswith("api/v1/br/") and "<" not in path:
                found_paths.append("/" + path.removeprefix("api/v1/br/"))

    walk(get_resolver().url_patterns, "")
    return [
        *sorted(set(found_paths)),
        "/offices/SSAE/WAY-RB/", "/offices/SSAE/WAY-RB/roles/", "/offices/SSAE/WAY-RB/live/", "/opening/SSAE/WAY-RB/",
        "/dashboard/admin/", "/map/layers/offices.geojson", "/map/layers/segments.geojson",
        "/reports/current_stock/", "/reports/stock_register/",
    ]  # fmt: skip


def test_no_answer_holds_the_name_of_a_store_alone(org, admin):
    # a sub-division may carry the same place name, so only places that no other office is called by are looked for
    others = set(Office.objects.filter(level__is_store=False).values_list("name_bn", flat=True))
    places = set(Office.objects.filter(level__is_store=True).values_list("place_bn", flat=True)) - others
    alone, read, shown = [], [], 0
    clients = [(admin, path) for path in lists()]
    for role, kind in (("DG-HQ", "hq"), ("DEN1-CTG", "den"), ("AEN-CML", "subdiv"), ("SSAE-CML", "incharge")):
        clients.append((as_(org, role), f"/dashboard/{kind}/"))
    clients += [(as_(org, "SK-CML"), "/dashboard/keeper/"), (as_(org, "REQ-CML"), "/m/home/")]
    for client, path in clients:
        res = get(client, path)
        if res.status_code != 200 or "json" not in res.headers.get("Content-Type", ""):
            continue  # a POST-only address, a file, or one that wants a filter
        read.append(path)
        for key, text in names_in(json.loads(res.content)):
            shown += text.startswith("SSAE/WAY-") and not text.isascii()
            if text in places and key not in PLACE_KEYS:
                alone.append((path, key, text))
    assert alone == []
    assert len(read) > 30 and shown > 300, (len(read), shown)  # the test really read answers with store names
    assert {
        "/offices/tree/",
        "/offices/SSAE/WAY-RB/",
        "/opening/",
        "/store-settings/",
        "/dashboard/hq/",
        "/m/home/",
    } <= set(read)


def test_no_other_code_builds_the_name():
    """The web has the same check (`frontend/src/features/br-org/storeName.test.ts`)."""
    apps = Path(__file__).resolve().parents[2]
    builds = re.compile(r"SSAE/WAY[-/ ]?(\{|%s)")
    allowed = {
        "br_org/settings_defs.py",  # the default of the setting
        "br_org/master_rows.py",  # the text that explains it
        "br_org/services.py",  # the key of an office (`make_key`), not its name
        "br_org/demo_cast.py",  # keys again
    }
    files = [
        path
        for path in apps.rglob("*")
        if path.suffix in {".py", ".html", ".j2", ".txt"} and not {"tests", "migrations"} & set(path.parts)
    ]
    found_in = {str(p.relative_to(apps)) for p in files if builds.search(p.read_text(encoding="utf-8"))}
    assert len(files) > 200 and found_in == allowed


def test_the_edit_form_gets_the_place_and_the_shown_name(org, admin):
    data = get(admin, "/offices/SSAE/WAY-RB/").json()
    assert (data["place_bn"], data["name_bn"]) == ("রাজবাড়ী", "SSAE/WAY-রাজবাড়ী")
    made = send(
        admin, "post", "/offices/",
        {"level": "SSAEWAY", "parent": "SUBDIV-DA", "display_code": "ZZ", "name_bn": "নতুন", "name_en": "New"},
    ).json()  # fmt: skip
    assert (made["name_en"], made["place_en"], made["status"]) == ("SSAE/WAY-New", "New", OfficeStatus.PREPARING)
