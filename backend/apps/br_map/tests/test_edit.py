# ruff: noqa: F811
"""8.4: editing details, places, jurisdiction ranges, audit, the event and permissions."""

from __future__ import annotations

import pytest

from apps.br_comms.models import Delivery
from apps.br_map import services
from apps.br_map.models import Jurisdiction, Place, RailLine, Station, TrackSegment
from apps.br_org.tests.test_api import admin, send  # noqa: F401  (fixture)
from apps.br_transfer.tests.test_transfer import lab  # noqa: F401  (fixture)
from core.audit.models import AuditLog

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(org):
    return services.import_demo_map()


# ---------------------------------------------------------------- stations
def test_editing_a_station_shows_in_its_popup_and_is_audited(org, admin, demo):
    res = send(
        admin,
        "patch",
        "/map/stations/CML/",
        {"platforms": 4, "elevation_m": "12.50", "zone": "East", "details_en": "Main store stop", "type": "JUNCTION"},
    )
    assert res.status_code == 200, res.content
    popup = send(admin, "get", "/map/stations/CML/").json()
    assert (
        popup["platforms"] == 4
        and popup["elevation_m"] == 12.5
        and popup["zone"] == "East"
        and popup["type"] == "JUNCTION"
    )
    assert popup["details_en"] == "Main store stop"
    row = AuditLog.objects.get(action="br_map.station.updated")
    assert row.changes["after"]["platforms"] == 4 and "platforms" in row.changes["before"]
    assert row.changes["after"]["elevation_m"] == "12.50"


def test_a_station_edit_cannot_move_it_or_empty_its_name(org, admin, demo):
    assert send(admin, "patch", "/map/stations/CML/", {"name_en": "  "}).status_code == 400
    assert send(admin, "patch", "/map/stations/CML/", {"type": "NOPE"}).status_code == 400
    before = Station.objects.get(code="CML")
    send(admin, "patch", "/map/stations/CML/", {"lat": "1.0", "code": "ZZ"})  # not in the serializer: ignored
    after = Station.objects.get(code="CML")
    assert (after.lat, after.lon, after.code) == (before.lat, before.lon, "CML")
    assert send(admin, "patch", "/map/stations/NOPE/", {"zone": "x"}).status_code == 404


def test_an_edit_raises_the_map_edited_event_for_the_admin_copy(
    org, admin, demo, settings, django_capture_on_commit_callbacks
):
    settings.BR_ADMIN_COPY_EMAIL = "copy@example.test"
    with django_capture_on_commit_callbacks(execute=True):
        send(admin, "patch", "/map/stations/CML/", {"zone": "North"})
    assert Delivery.objects.filter(event_code="br.map.edited", address="copy@example.test").count() == 1


# ---------------------------------------------------------------- lines and segments
def test_editing_a_line_and_a_segment_override(org, admin, demo):
    assert send(admin, "patch", "/map/lines/L01/", {"mps_kmh": 110, "traction": "Electric"}).status_code == 200
    line = RailLine.objects.get(code="L01")
    assert (line.mps_kmh, line.traction) == (110, "Electric")
    seg = TrackSegment.objects.filter(line=line).first()
    res = send(admin, "patch", f"/map/segments/{seg.pk}/", {"gauge": "DG", "mps_kmh": 60})
    assert res.status_code == 200 and res.json()["gauge"] == "DG" and res.json()["mps_kmh"] == 60
    send(admin, "patch", f"/map/segments/{seg.pk}/", {"gauge": ""})  # blank = the line's own
    assert send(admin, "get", f"/map/segments/{seg.pk}/").json()["gauge"] == line.gauge
    assert AuditLog.objects.filter(action__in=["br_map.line.updated", "br_map.segment.updated"]).count() == 3
    assert send(admin, "patch", "/map/lines/L01/", {"gauge": ""}).status_code == 400


# ---------------------------------------------------------------- places
def test_a_place_is_created_by_a_click_edited_and_validated(org, admin, demo):
    body = {
        "kind": "LEVEL_CROSSING",
        "name_bn": "গেট ১",
        "name_en": "Gate 1",
        "lat": "23.46",
        "lon": "91.18",
        "line": "L01",
        "km": "42.5",
    }
    res = send(admin, "post", "/map/places/", body)
    assert res.status_code == 201, res.content
    pid = res.json()["id"]
    assert res.json()["line"] == "L01" and res.json()["km"] == 42.5
    assert (
        send(admin, "patch", f"/map/places/{pid}/", {"details_en": "Manned", "lat": "23.5"}).json()["details_en"]
        == "Manned"
    )
    assert send(admin, "post", "/map/places/", {**body, "lat": "123"}).status_code == 400
    assert send(admin, "post", "/map/places/", {**body, "line": "NOPE"}).status_code == 400
    assert send(admin, "post", "/map/places/", {**body, "name_en": " "}).status_code == 400
    assert send(admin, "post", "/map/places/", {**body, "kind": "MOON"}).status_code == 400
    assert Place.objects.count() == 1
    assert set(AuditLog.objects.values_list("action", flat=True)) >= {
        "br_map.place.created",
        "br_map.place.updated",
    }
    assert any(
        f["properties"]["name_en"] == "Gate 1"
        for f in send(admin, "get", "/map/layers/places.geojson").json()["features"]
    )


# ---------------------------------------------------------------- jurisdiction
def ranges(*rows):
    return {"ranges": [{"km_from": a, "km_to": b, "office": o} for a, b, o in rows]}


def test_the_jurisdiction_editor_replaces_the_ranges_and_keeps_them_on_reimport(org, admin, demo):
    line = RailLine.objects.get(code="L01")
    end = float(line.segments.order_by("-seq").first().km_to)
    body = ranges((0, 20, "SSAE/WAY-LKM"), (20, end, "SSAE/WAY-CML"))
    res = send(admin, "put", "/map/lines/L01/jurisdiction/", body)
    assert res.status_code == 200, res.content
    got = res.json()["jurisdiction"]
    assert [(j["km_from"], j["km_to"], j["office"], j["auto"]) for j in got] == [
        (0, 20, "SSAE/WAY-LKM", False),
        (20, end, "SSAE/WAY-CML", False),
    ]
    services.import_demo_map()
    assert Jurisdiction.objects.filter(line=line, auto=False).count() == 2  # the hand-made rows stay
    assert Jurisdiction.objects.filter(line=line, auto=True).count() == 0  # nothing left uncovered to auto-fill
    audit = AuditLog.objects.get(action="br_map.jurisdiction.updated")
    assert len(audit.changes["after"]) == 2 and audit.changes["before"]
    added = AuditLog.objects.filter(action="br_map.jurisdiction.range_added")
    assert added.count() == 2 and AuditLog.objects.filter(action="br_map.jurisdiction.range_removed").count() >= 1
    assert res.json()["gaps"] == []  # the two ranges cover the line


def test_a_stretch_with_no_store_is_saved_and_reported_as_a_gap(org, admin, demo):
    line = RailLine.objects.get(code="L01")
    end = float(line.segments.order_by("-seq").first().km_to)
    res = send(admin, "put", "/map/lines/L01/jurisdiction/", ranges((5, 20, "SSAE/WAY-LKM")))
    assert res.status_code == 200
    assert res.json()["gaps"] == [{"km_from": 0, "km_to": 5}, {"km_from": 20, "km_to": end}]  # D-BR-052


@pytest.mark.parametrize(
    "rows,code",
    [
        (((0, 20, "SSAE/WAY-LKM"), (10, 25, "SSAE/WAY-CML")), "overlap"),
        (((10, 5, "SSAE/WAY-LKM"),), "range"),
        (((5, 5, "SSAE/WAY-LKM"),), "range"),
        (((0, 99999, "SSAE/WAY-LKM"),), "beyond_line"),
        (((0, 10, "SUB-DIV-NOPE"),), "office"),
        (((0, 10, "SUBDIV-CTG"),), "office"),  # not a store-level office
    ],
)
def test_bad_jurisdiction_ranges_are_refused_and_change_nothing(org, admin, demo, rows, code):
    before = list(Jurisdiction.objects.filter(line__code="L01").values_list("pk", flat=True))
    res = send(admin, "put", "/map/lines/L01/jurisdiction/", ranges(*rows))
    assert res.status_code == 400
    assert res.json()["error"]["details"][0]["code"] == code or code in str(res.json())
    assert list(Jurisdiction.objects.filter(line__code="L01").values_list("pk", flat=True)) == before


def test_touching_ranges_and_gaps_are_allowed(org, admin, demo):
    res = send(
        admin,
        "put",
        "/map/lines/L01/jurisdiction/",
        ranges((0, 10, "SSAE/WAY-LKM"), (10, 20, "SSAE/WAY-CML"), (25, 30, "SSAE/WAY-LKM")),
    )
    assert res.status_code == 200
    assert send(admin, "put", "/map/lines/NOPE/jurisdiction/", ranges()).status_code == 404


# ---------------------------------------------------------------- permission
def test_only_br_map_edit_may_change_anything(org, lab, demo):
    c = lab.c["ssae_cml"]
    seg = TrackSegment.objects.first()
    calls = [
        ("patch", "/map/stations/CML/", {"zone": "x"}),
        ("patch", "/map/lines/L01/", {"mps_kmh": 1}),
        ("patch", f"/map/segments/{seg.pk}/", {"mps_kmh": 1}),
        ("post", "/map/places/", {"name_bn": "a", "name_en": "a", "lat": "23", "lon": "90"}),
        ("put", "/map/lines/L01/jurisdiction/", ranges()),
    ]
    for method, path, body in calls:
        assert send(c, method, path, body).status_code == 403, path
    assert send(c, "get", "/map/stations/CML/").status_code == 200  # viewing is still allowed
    assert Station.objects.get(code="CML").zone == "" and Place.objects.count() == 0
    assert not AuditLog.objects.filter(action__startswith="br_map.").exists()


# ---------------------------------------------------------------- audit phase 8 fixes
def test_out_of_range_numbers_are_a_400_not_a_500(org, admin, demo):
    assert send(admin, "patch", "/map/stations/CML/", {"platforms": 99999}).status_code == 400
    assert send(admin, "patch", "/map/lines/L01/", {"mps_kmh": 99999}).status_code == 400
    assert (
        send(admin, "patch", f"/map/segments/{TrackSegment.objects.first().pk}/", {"mps_kmh": 99999}).status_code == 400
    )


def test_a_new_demo_import_does_not_undo_a_hand_edit(org, admin, demo):
    send(admin, "patch", "/map/stations/CML/", {"name_en": "Cumilla Edited"})
    send(admin, "patch", "/map/lines/L01/", {"name_en": "Line Edited", "mps_kmh": 42})
    services.import_demo_map()
    assert Station.objects.get(code="CML").name_en == "Cumilla Edited"
    line = RailLine.objects.get(code="L01")
    assert (line.name_en, line.mps_kmh) == ("Line Edited", 42)


def test_a_demo_import_leaves_osm_stations_alone(org, demo):
    Station.objects.filter(code="CML").update(source="OSM", name_en="From OSM")
    services.import_demo_map()
    assert Station.objects.get(code="CML").name_en == "From OSM"


def test_an_osm_import_keeps_the_hand_edited_details_of_a_line(org, admin, demo, tmp_path):
    send(admin, "patch", "/map/lines/L01/", {"name_en": "Line Edited", "mps_kmh": 42})
    from apps.br_map.tests.test_map import osm_files

    rails, defs, *_ = osm_files(tmp_path)
    defs.write_text(defs.read_text(encoding="utf-8").replace('"LX"', '"L01"'), encoding="utf-8")
    services.import_osm(rails, None, defs)
    line = RailLine.objects.get(code="L01")
    assert (line.name_en, line.mps_kmh, line.source) == ("Line Edited", 42, "MANUAL")


def test_a_place_can_be_hidden_and_restored_but_a_station_in_use_cannot(org, admin, demo):
    made = send(
        admin,
        "post",
        "/map/places/",
        {"kind": "BRIDGE", "name_bn": "সেতু", "name_en": "Bridge", "lat": "23.8", "lon": "90.4"},
    ).json()
    pid = made["id"]
    assert send(admin, "patch", f"/map/places/{pid}/", {"active": False}).status_code == 200
    ids = lambda hidden: [  # noqa: E731
        f["properties"]["id"]
        for f in send(admin, "get", f"/map/layers/places.geojson{'?hidden=1' if hidden else ''}").json()["features"]
    ]
    assert pid not in ids(False) and pid in ids(True)  # the map skips it; an editor can still list it
    assert send(admin, "patch", f"/map/places/{pid}/", {"active": True}).status_code == 200
    assert pid in ids(False)
    refused = send(admin, "patch", "/map/stations/CML/", {"active": False})
    assert refused.status_code == 400  # a line runs through it (D-BR-048 (20))
    assert Station.objects.get(code="CML").active is True
