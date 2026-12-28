# ruff: noqa: E501
"""8.1: the demo import, the OSM import, km continuity, the layers as valid GeoJSON and the office numbers by scope."""

from __future__ import annotations

import itertools
import json
from decimal import Decimal as D
from pathlib import Path
from unittest import mock

import pytest

from apps.br_map import services
from apps.br_map.models import Jurisdiction, Place, RailLine, Station, TrackSegment
from apps.br_map.sources import haversine_km, path_km
from apps.br_org.models import Office, Section
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import send
from apps.br_transfer.tests.test_transfer import lab  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
DOCS = Path(__file__).resolve().parents[4] / "docs" / "data"
KINDS = ["lines", "segments", "stations", "offices", "places"]


@pytest.fixture
def demo(org):
    return services.import_demo_map()


def valid_geojson(data):
    assert data["type"] == "FeatureCollection" and isinstance(data["features"], list)
    for f in data["features"]:
        assert f["type"] == "Feature" and isinstance(f["properties"], dict)
        g = f["geometry"]
        assert g["type"] in ("Point", "LineString")
        coords = [g["coordinates"]] if g["type"] == "Point" else g["coordinates"]
        assert coords and all(len(c) == 2 and -180 <= c[0] <= 180 and -90 <= c[1] <= 90 for c in coords)
        if g["type"] == "LineString":
            assert len(coords) >= 2


# ---------------------------------------------------------------- demo import
def test_the_demo_import_creates_every_station_line_and_segment(org, demo):
    file = json.loads((services.DATA / "stations-demo.json").read_text(encoding="utf-8"))
    assert Station.objects.count() == len(file["stations"]) == 86
    assert RailLine.objects.count() == len(file["lines"])
    assert TrackSegment.objects.count() == sum(len(x["stations"]) - 1 for x in file["lines"])
    assert demo.unmatched_codes == [] and demo.straight_segments == TrackSegment.objects.count()
    assert Station.objects.get(code="DA").type == "JUNCTION" and Station.objects.get(code="NJ").type == "TERMINAL"


def test_segment_km_run_on_without_a_gap_and_match_the_geometry(org, demo):
    for line in RailLine.objects.all():
        segs = list(line.segments.order_by("seq"))
        assert segs[0].km_from == 0
        for a, b in itertools.pairwise(segs):
            assert a.km_to == b.km_from  # continuity
        assert segs[-1].km_to == sum((s.length_km for s in segs), D(0))
        for s in segs:
            coords = [tuple(c) for c in s.geometry["coordinates"]]
            assert abs(float(s.length_km) - path_km(coords)) < 0.002
        whole = [tuple(c) for c in line.geometry["coordinates"]]
        assert abs(path_km(whole) - float(segs[-1].km_to)) < 0.05 + 0.001 * len(segs)


def test_a_second_import_changes_nothing(org, demo):
    before = (
        Station.objects.count(),
        RailLine.objects.count(),
        TrackSegment.objects.count(),
        Jurisdiction.objects.count(),
    )
    ids = set(TrackSegment.objects.values_list("pk", flat=True))
    again = services.import_demo_map()
    assert before == (
        Station.objects.count(),
        RailLine.objects.count(),
        TrackSegment.objects.count(),
        Jurisdiction.objects.count(),
    )
    assert ids == set(TrackSegment.objects.values_list("pk", flat=True))  # same rows, so attachments stay attached
    assert again.stations_created == 0


def test_the_app_data_copies_equal_the_docs(org):
    assert DOCS.exists(), "mount docs/ beside the backend (docker-compose.yml does)"
    for name in ("stations-demo.json", "lines-define.json"):
        assert (services.DATA / name).read_bytes() == (DOCS / name).read_bytes()


# ---------------------------------------------------------------- jurisdiction
def test_every_segment_goes_to_the_nearest_store_and_ranges_cover_the_line(org, demo):
    for line in RailLine.objects.all():
        ranges = list(line.jurisdictions.order_by("km_from"))
        assert ranges, line.code
        assert ranges[0].km_from == 0 and ranges[-1].km_to == found(line.segments.order_by("-seq").first()).km_to
        for a, b in itertools.pairwise(ranges):
            assert a.km_to == b.km_from and a.office_id != b.office_id  # neighbours with one store are merged
    cml = Office.objects.get(key="SSAE/WAY-CML")
    pos = services.office_positions(org)
    seg = TrackSegment.objects.filter(line__jurisdictions__office=cml).first()
    assert seg is not None and cml.pk in pos


def test_a_hand_made_range_survives_a_new_import_and_an_auto_one_is_rebuilt(org, demo):
    line = RailLine.objects.get(code="L01")
    office = Office.objects.get(organization=org, key="SSAE/WAY-LKM")
    manual = Jurisdiction.objects.create(
        organization=org, line=line, km_from=D(0), km_to=D(1), office=office, auto=False
    )
    services.import_demo_map()
    assert Jurisdiction.objects.filter(pk=manual.pk).exists()
    assert not Jurisdiction.objects.filter(
        line=line, auto=True, km_from__lt=1, km_to__lte=1
    ).exists()  # not overwritten


def test_a_section_that_overlaps_a_range_is_linked_to_its_line(org, demo):
    j = found(Jurisdiction.objects.filter(auto=True).select_related("office").first())
    section = Section.objects.create(
        organization=org, office=j.office, name_bn="অংশ", name_en="Part", km_from=j.km_from, km_to=j.km_to
    )
    services.import_demo_map()
    section.refresh_from_db()
    assert section.line_id == j.line_id


# ---------------------------------------------------------------- OSM import
def osm_files(tmp_path):
    da, tj = Station.objects.get(code="DA"), Station.objects.get(code="TJN")
    pa, pb = (float(da.lon), float(da.lat)), (float(tj.lon), float(tj.lat))
    mid = (
        round((pa[0] + pb[0]) / 2 + 0.004, 6),
        round((pa[1] + pb[1]) / 2 - 0.004, 6),
    )  # a bend the straight line does not have
    ways = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"railway": "rail", "usage": "main", "@id": "way/1"},
             "geometry": {"type": "LineString", "coordinates": [list(pa), list(mid), list(pb)]}},
            {"type": "Feature", "properties": {"railway": "rail", "service": "yard", "@id": "way/2"},
             "geometry": {"type": "LineString", "coordinates": [list(pa), [pa[0] + 0.01, pa[1]]]}},
            {"type": "Feature", "properties": {"railway": "station", "name": "Dhaka Kamalapur", "name:en": "Dhaka Kamalapur", "@id": "node/7"},
             "geometry": {"type": "Point", "coordinates": [pa[0] + 0.0001, pa[1]]}},
            {"type": "Feature", "properties": {"railway": "station", "name": "Nowhere Road", "@id": "node/8"},
             "geometry": {"type": "Point", "coordinates": [91.0, 24.0]}},
        ],
    }  # fmt: skip
    f = tmp_path / "railways.geojson"
    f.write_text(json.dumps(ways), encoding="utf-8")
    defs = tmp_path / "lines.json"
    defs.write_text(
        json.dumps(
            {
                "lines": [
                    {
                        "code": "LX",
                        "name_en": "Test",
                        "name_bn": "টেস্ট",
                        "gauge": "BG",
                        "track": "S",
                        "stations": ["DA", "TJN"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    return f, defs, pa, pb, mid


def test_the_osm_import_follows_the_ways_matches_stations_and_reports_the_rest(org, demo, tmp_path):
    f, defs, pa, pb, mid = osm_files(tmp_path)
    report = services.import_osm(f, None, defs)
    seg = TrackSegment.objects.get(line__code="LX")
    coords = [tuple(c) for c in seg.geometry["coordinates"]]
    assert mid in coords and len(coords) >= 4  # the path took the bend, not the straight line
    assert seg.length_km > D(str(round(haversine_km(pa, pb), 3)))
    da = Station.objects.get(code="DA")
    assert da.osm_id == "node/7" and da.source == "OSM"
    assert report.unmatched_osm == ["Nowhere Road"] and report.stations_updated == 1
    assert report.straight_segments == 0
    again = services.import_osm(f, None, defs)
    assert TrackSegment.objects.filter(line__code="LX").count() == 1 and again.lines == 1  # idempotent


def test_a_station_far_from_every_way_is_drawn_straight_and_counted(org, demo, tmp_path):
    f, defs, *_ = osm_files(tmp_path)
    far = json.loads(defs.read_text())
    far["lines"][0]["stations"] = ["DA", "CHP"]  # Chandpur is nowhere near the one way in the file
    defs.write_text(json.dumps(far))
    report = services.import_osm(f, None, defs)
    assert report.straight_segments == 1


def test_a_line_that_names_an_unknown_station_is_reported(org, demo, tmp_path):
    f, defs, *_ = osm_files(tmp_path)
    d = json.loads(defs.read_text())
    d["lines"][0]["stations"] = ["DA", "ZZZ", "TJN"]
    defs.write_text(json.dumps(d))
    assert services.import_osm(f, None, defs).unmatched_codes == ["ZZZ"]


def test_with_no_stations_yet_the_osm_stations_become_the_stations(org, tmp_path):
    RailLine.objects.all().delete()  # the seeded demo network goes, lines first
    Station.objects.all().delete()
    f = tmp_path / "w.geojson"
    f.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"railway": "station", "name": "Alpha", "ref": "ALP", "@id": "node/1"},
                        "geometry": {"type": "Point", "coordinates": [90.1, 23.1]},
                    }
                ],
            }
        )
    )
    d = tmp_path / "d.json"
    d.write_text(json.dumps({"lines": []}))
    assert services.import_osm(f, None, d).stations_created == 1 and Station.objects.get().code == "ALP"


# ---------------------------------------------------------------- API
@pytest.mark.parametrize("kind", KINDS)
def test_every_layer_is_valid_geojson(org, lab, demo, kind):  # noqa: F811
    Place.objects.create(
        organization=org, kind="BRIDGE", name_bn="সেতু", name_en="Bridge", lat=D("23.7"), lon=D("90.4")
    )
    res = send(lab.c["sk_cml"], "get", f"/map/layers/{kind}.geojson")
    assert res.status_code == 200
    data = res.json()
    valid_geojson(data)
    assert data["features"], kind


def test_a_layer_has_the_counts_of_the_import(org, lab, demo):  # noqa: F811
    assert len(send(lab.c["sk_cml"], "get", "/map/layers/stations.geojson").json()["features"]) == 86
    assert (
        len(send(lab.c["sk_cml"], "get", "/map/layers/segments.geojson").json()["features"])
        == TrackSegment.objects.count()
    )
    segs = send(lab.c["sk_cml"], "get", "/map/layers/segments.geojson").json()["features"]
    assert all(f["properties"]["office"] for f in segs)  # every segment has its store


def test_every_office_says_which_zone_it_belongs_to(org, lab, demo):  # noqa: F811
    feats = {
        f["properties"]["key"]: f["properties"]
        for f in send(lab.c["sk_lkm"], "get", "/map/layers/offices.geojson").json()["features"]
    }
    assert feats["SSAE/WAY-CML"]["zone"] == "CE-E" and feats["SSAE/WAY-LKM"]["zone"] == "CE-E"
    assert all(p["zone"] == "" for p in feats.values() if p["level"] == "HQ")  # HQ is above the zones
    west = [p for p in feats.values() if p["level"] == "SSAEWAY" and p["zone"] == "CE-W"]
    assert west, "some stores sit under the West zone"
    assert all(p["zone"] in ("CE-E", "CE-W") for p in feats.values() if p["level"] == "SSAEWAY")


def test_the_office_numbers_are_shown_only_for_offices_in_scope(org, lab, demo):  # noqa: F811
    lab.made(200)  # Laksam holds stock
    feats = {
        f["properties"]["key"]: f["properties"]
        for f in send(lab.c["sk_lkm"], "get", "/map/layers/offices.geojson").json()["features"]
    }
    assert feats["SSAE/WAY-LKM"]["in_scope"] and feats["SSAE/WAY-LKM"]["kpi"]["items"] > 0
    cml = feats["SSAE/WAY-CML"]
    assert not cml["in_scope"] and "kpi" not in cml  # only name, level and contacts
    assert cml["level"] and cml["name_bn"]
    assert all("kpi" not in p for k, p in feats.items() if k != "SSAE/WAY-LKM")
    wide = {
        f["properties"]["key"]: f["properties"]
        for f in send(lab.c["aen"], "get", "/map/layers/offices.geojson").json()["features"]
    }
    assert wide["SSAE/WAY-CML"]["in_scope"] and wide["SSAE/WAY-LKM"]["in_scope"]  # an AEN reaches both


def test_an_unknown_layer_is_404_and_a_person_without_the_map_right_is_refused(org, lab, demo):  # noqa: F811
    assert send(lab.c["sk_cml"], "get", "/map/layers/rivers.geojson").status_code == 404
    from apps.br_org.tests.test_api import client_for
    from apps.br_org.tests.test_scope import person

    nobody = client_for(person("map-nobody"), org)
    assert send(nobody, "get", "/map/layers/lines.geojson").status_code == 403


def test_the_popups_name_the_line_the_stations_and_the_people_responsible(org, lab, demo):  # noqa: F811
    c = lab.c["sk_cml"]
    seg = found(TrackSegment.objects.filter(line__code="L01").first())
    d = send(c, "get", f"/map/segments/{seg.pk}/").json()
    assert d["line"]["code"] == "L01" and d["gauge"] and d["length_km"] > 0 and d["stations"][0] == "DA"
    assert d["responsible"]["office"].startswith("SSAE/WAY-")
    assert {x["level"] for x in d["responsible"]["chain"]} >= {"SSAEWAY", "SUBDIV", "DIV"}
    st = send(c, "get", "/map/stations/CML/").json()
    assert st["name_en"] and st["lines"] and st["responsible"]["office"] == "SSAE/WAY-CML"
    assert any(h["post"] == "SK" for o in st["responsible"]["chain"] for h in o["holders"])
    ln = send(c, "get", "/map/lines/L01/").json()
    assert ln["jurisdiction"] and ln["stations"][0] == "DA"
    assert send(c, "get", "/map/stations/NOPE/").status_code == 404
    assert send(c, "get", "/map/segments/not-a-uuid/").status_code == 404
    assert send(c, "get", "/map/rivers/x/").status_code == 404


def test_a_station_that_is_no_stores_own_gets_the_store_of_its_jurisdiction(org, lab, demo):  # noqa: F811
    """8.1 / D-BR-063: the popup falls back to the store whose km range covers the station."""
    from apps.br_org.models import Office

    owned = set(Office.objects.exclude(station_code="").values_list("station_code", flat=True))
    seg = TrackSegment.objects.filter(line__code="L01").exclude(from_station__code__in=owned).first()
    assert seg is not None
    d = send(lab.c["sk_cml"], "get", f"/map/stations/{seg.from_station.code}/").json()
    assert d["responsible"]["office"].startswith("SSAE/WAY-")


def test_map_records_take_core_attachments(org):
    from core.files import owners

    for kind in ("station", "segment", "line", "place"):
        assert owners.get(f"br_map.{kind}") is not None


def test_a_store_role_reads_map_attachments_but_cannot_add_one(org, lab, demo):  # noqa: F811
    """UPSTREAM-009: the list is open to every holder of the view permissions; adding follows `br.map.edit`."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    station = Station.objects.get(code="CML")
    keeper = lab.c["sk_lkm"]
    listing = keeper.get(f"/api/v1/attachments/?owner_type=br_map.station&owner_id={station.pk}")
    assert listing.status_code == 200
    body = {
        "owner_type": "br_map.station", "owner_id": str(station.pk),
        "file": SimpleUploadedFile("photo.pdf", b"%PDF-1.7\nx\n%%EOF"),
    }  # fmt: skip
    assert keeper.post("/api/v1/attachments/", body, format="multipart").status_code == 404  # may read, may not add


def test_the_demo_seed_step_loads_the_network(org):
    from django.core.management import call_command

    call_command("seed_br_demo", "--only", "demo_map")
    assert Station.objects.count() == 86
    rows = Jurisdiction.objects.filter(line__code="L04").order_by("km_from")
    assert rows.filter(office__key="SSAE/WAY-CML").exists()  # the nearest-store rule gives Cumilla its part here


def test_the_demo_seed_step_gives_cumilla_its_range_when_the_rule_gives_none(org):
    from apps.br_map.seeds import seed_demo_map
    from apps.br_org.seeding import SeedContext

    seed_demo_map(SeedContext("demo_map"))
    rows = Jurisdiction.objects.filter(line__code="L04").order_by("km_from")
    rows.filter(office__key="SSAE/WAY-CML").delete()  # as after an OpenStreetMap import
    with mock.patch("apps.br_map.seeds.services.import_demo_map") as again:
        again.return_value.stations_created = again.return_value.lines = 0
        seed_demo_map(SeedContext("demo_map"))
        seed_demo_map(SeedContext("demo_map"))  # nothing doubled
    own = rows.get(office__key="SSAE/WAY-CML", auto=False)
    assert (str(own.km_from), str(own.km_to)) == ("45.277", "71.300")
    assert not rows.exclude(pk=own.pk).filter(km_from__lt=own.km_to, km_to__gt=own.km_from).exists()


# ---------------------------------------------------------------- 8.3: office popup and screen config
def test_the_office_popup_has_people_for_everyone_and_numbers_only_in_scope(org, lab, demo):  # noqa: F811
    lab.made(200)
    lkm = Office.objects.get(organization=org, key="SSAE/WAY-LKM")
    cml = Office.objects.get(organization=org, key="SSAE/WAY-CML")
    own = send(lab.c["sk_lkm"], "get", f"/map/offices/{lkm.pk}/").json()
    assert own["in_scope"] and own["kpi"]["items"] > 0 and own["level"] == "SSAEWAY"
    assert any(h["post"] == "SK" and h["mobile"] is not None for h in own["holders"])
    assert all("user_id" not in h for h in own["holders"])  # only br.hrm.manage gets the profile id
    other = send(lab.c["sk_lkm"], "get", f"/map/offices/{cml.pk}/").json()
    assert not other["in_scope"] and "kpi" not in other  # name, level and contacts only
    assert other["name_bn"] and other["level"] and other["holders"]
    for h in other["holders"]:  # D-BR-048 (19): name and post only; the office's own phone and e-mail are on the office
        assert h["name_en"] and h["post"] and not {"mobile", "email", "user_id"} & set(h)
    assert send(lab.c["sk_lkm"], "get", "/map/offices/not-a-uuid/").status_code == 404
    import uuid

    assert send(lab.c["sk_lkm"], "get", f"/map/offices/{uuid.uuid4()}/").status_code == 404


@pytest.mark.setting("br.map.label_min_zoom")
def test_the_config_reads_the_label_zoom_setting_and_falls_back_on_a_bad_value(org, lab):  # noqa: F811
    from core.settings_registry import services as settings_services

    assert send(lab.c["sk_cml"], "get", "/map/config/").json()["label_min_zoom"] == {
        "major": 6,
        "junction": 8,
        "all": 10,
    }
    settings_services.set_value(
        lab.admin, "br.map.label_min_zoom", '{"major":5,"junction":7,"all":9}', organization=org
    )
    assert send(lab.c["sk_cml"], "get", "/map/config/").json()["label_min_zoom"] == {
        "major": 5,
        "junction": 7,
        "all": 9,
    }
    settings_services.set_value(lab.admin, "br.map.label_min_zoom", "not json", organization=org)
    assert send(lab.c["sk_cml"], "get", "/map/config/").json()["label_min_zoom"]["all"] == 10


def test_auto_ranges_never_overlap_a_hand_made_one(org, demo):
    line = RailLine.objects.get(code="L01")
    office = Office.objects.get(organization=org, key="SSAE/WAY-LKM")
    Jurisdiction.objects.create(organization=org, line=line, km_from=D(0), km_to=D(1), office=office, auto=False)
    Jurisdiction.objects.create(organization=org, line=line, km_from=D(5), km_to=D(7), office=office, auto=False)
    services.import_demo_map()
    rows = sorted(Jurisdiction.objects.filter(line=line), key=lambda j: j.km_from)
    for a, b in itertools.pairwise(rows):
        assert a.km_to <= b.km_from, (a.km_from, a.km_to, b.km_from, b.km_to)


def test_the_grid_snap_finds_the_same_node_as_a_full_scan(tmp_path):
    import json
    import math

    from apps.br_map import sources

    way = [[90.0 + i * 0.013, 23.0 + (i % 7) * 0.004] for i in range(400)]
    rails = tmp_path / "rail.geojson"
    rails.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"railway": "rail"},
                        "geometry": {"type": "LineString", "coordinates": way},
                    }
                ],
            }
        )
    )
    src = sources.OsmSource.load(rails)
    for p in [(90.2, 23.01), (92.0, 23.0), (95.0, 25.0), (91.3, 23.02)]:
        k = math.cos(math.radians(p[1]))
        brute = min(src._nodes, key=lambda n: (n[0] - p[0]) ** 2 * k * k + (n[1] - p[1]) ** 2)
        expected = brute if sources.haversine_km(p, brute) <= sources.SNAP_KM else None
        assert src._snap(p) == expected


def test_the_osm_stations_file_gives_stations_and_halts_from_points_and_polygons(tmp_path):
    """8.1: `railway=halt` is a HALT station, a polygon station is placed at its centre, a nameless one is skipped."""
    rails = tmp_path / "rails.geojson"
    rails.write_text(json.dumps({"type": "FeatureCollection", "features": []}))
    stations = tmp_path / "stations.geojson"
    point = {"type": "Point", "coordinates": [90.4, 23.8]}
    square = {
        "type": "Polygon",
        "coordinates": [[[90.0, 23.0], [90.2, 23.0], [90.2, 23.2], [90.0, 23.2], [90.0, 23.0]]],
    }
    items = [
        ({"railway": "station", "name": "Alpha", "ref": "ALP"}, point),
        ({"railway": "halt", "name:en": "Beta halt", "name:bn": "বেটা"}, point),
        ({"railway": "station", "name": "Gamma"}, square),
        ({"railway": "station"}, point),  # no name: left out
    ]
    stations.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [{"type": "Feature", "properties": p, "geometry": g} for p, g in items],
            }
        )
    )
    from apps.br_map import sources

    found = sources.OsmSource.load(rails, stations).stations()
    assert [(s.name_en, s.type) for s in found] == [("Alpha", "REGULAR"), ("Beta halt", "HALT"), ("Gamma", "REGULAR")]
    gamma = found[2]
    assert (round(gamma.lon, 1), round(gamma.lat, 1)) == (90.1, 23.1)  # the centre of the polygon


def test_the_two_import_commands_run_and_the_osm_one_refuses_a_missing_file(org, demo, tmp_path):
    """8.1: `import_demo_map` and `import_osm --file ...` through their command entry points."""
    import io

    from django.core.management import call_command
    from django.core.management.base import CommandError

    out = io.StringIO()
    call_command("import_demo_map", stdout=out)
    assert "demo map imported" in out.getvalue()
    f, defs, *_ = osm_files(tmp_path)
    out = io.StringIO()
    call_command("import_osm", file=str(f), lines=str(defs), stdout=out)
    assert "OSM imported" in out.getvalue() and "Nowhere Road" in out.getvalue()
    with pytest.raises(CommandError):
        call_command("import_osm", file=str(tmp_path / "missing.geojson"))


def test_station_names_match_without_the_words_station_and_junction():
    """8.1 / D-BR-070: found with the real OSM export: "Bogura Railway Station" is our "Bogura"."""
    from apps.br_map.sources import _norm

    assert _norm("Bogura Railway Station") == _norm("Bogura") == "bogura"
    assert _norm("Abdulpur Junction") == _norm("Abdulpur")
    assert _norm("Santahar Junction") == "santahar" and _norm("Feni Junction") == _norm("Feni")
    assert _norm("Ghorashal Flag") == "ghorashal flag"  # a different place keeps its own name
    assert _norm("Junction") == "junction"  # nothing left to compare: keep the word


def test_station_buildings_drawn_as_polygons_become_one_point_each_at_their_centre(tmp_path):
    """8.1: OSM draws many stations as areas; a Polygon and a MultiPolygon give one station at the centre of the ring."""
    from apps.br_map.sources import OsmSource

    square = [[90.0, 23.0], [90.2, 23.0], [90.2, 23.2], [90.0, 23.2], [90.0, 23.0]]
    f = tmp_path / "areas.geojson"
    f.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"railway": "station", "name": "Area A", "@id": "way/1"},
                        "geometry": {"type": "Polygon", "coordinates": [square]},
                    },
                    {
                        "type": "Feature",
                        "properties": {"railway": "halt", "name:en": "Area B", "name:bn": "এলাকা", "@id": "way/2"},
                        "geometry": {"type": "MultiPolygon", "coordinates": [[square]]},
                    },
                    {
                        "type": "Feature",
                        "properties": {"railway": "station"},  # no name: skipped, not a crash
                        "geometry": {"type": "Polygon", "coordinates": [square]},
                    },
                ],
            }
        )
    )
    points = OsmSource.load(f).stations()
    assert [p.name_en for p in points] == ["Area A", "Area B"] and points[1].name_bn == "এলাকা"
    assert all(abs(p.lon - 90.08) < 0.05 and abs(p.lat - 23.08) < 0.05 for p in points)  # the mean of the ring points
