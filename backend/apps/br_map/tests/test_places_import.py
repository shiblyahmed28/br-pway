"""D-BR-083: level crossings and rail bridges from OpenStreetMap."""

from __future__ import annotations

import json
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.br_map import services, services_edit, services_places
from apps.br_map.models import Place, TrackSegment
from apps.br_map.selectors import place_detail, places_layer
from apps.br_org.tests.found import found
from apps.br_org.tests.test_scope import holder

pytestmark = pytest.mark.django_db


@pytest.fixture
def track(org):
    """The straight track of one demo segment: its two ends and a function for a point beside it."""
    services.import_demo_map()
    segment = TrackSegment.objects.filter(organization=org, line__code="L1").order_by("seq").first() or (
        TrackSegment.objects.filter(organization=org).order_by("line__code", "seq").first()
    )
    ends = found(segment).geometry["coordinates"]
    a, b = ends[0], ends[-1]

    def at(share, east=0.0):
        return {"lon": a[0] + share * (b[0] - a[0]) + east, "lat": a[1] + share * (b[1] - a[1])}

    return segment, at


def crossing(pk, point, **tags):
    return {"type": "node", "id": pk, **point, "tags": {"railway": "level_crossing", **tags}}


def bridge(pk, point, **tags):
    ends = [{**point, "lat": point["lat"] - 0.0001}, {**point, "lat": point["lat"] + 0.0001}]
    return {"type": "way", "id": pk, "geometry": ends, "tags": {"railway": "rail", "bridge": "yes", **tags}}


def load(tmp_path, *elements):
    f = tmp_path / "places.json"
    f.write_text(json.dumps({"elements": elements}), encoding="utf-8")
    return services_places.import_osm_places(f)


def test_a_crossing_gets_the_line_the_km_and_a_name_and_a_second_import_adds_nothing(org, track, tmp_path):
    segment, at = track
    data = [crossing(1, at(0.5)), crossing(2, at(0.5, east=0.0002)), crossing(3, at(0.5, east=0.5))]
    report = load(tmp_path, *data)
    assert (report.created, report.merged, report.off_line) == (1, 1, 1)  # the twin track, and one far from every line
    place = Place.objects.get()
    middle = (segment.km_from + segment.km_to) / 2
    assert abs(place.km - middle) < 1 and place.source == "OSM" and place.osm_id == "node/1"
    assert place.name_en.startswith("Level crossing, ") and place.name_bn.startswith("লেভেল ক্রসিং, ")
    again = load(tmp_path, *data)
    assert (again.created, again.updated) == (0, 1) and Place.objects.count() == 1


def test_a_bridge_takes_a_bridge_name_but_not_the_name_of_the_railway(org, track, tmp_path):
    _, at = track
    load(
        tmp_path,
        bridge(1, at(0.3), name="Dhaka-Chittagong Railway"),
        bridge(2, at(0.7), **{"name": "ঘোড়াশাল রেলওয়ে সেতু", "name:en": "Ghorashal Railway Bridge"}),
        bridge(3, at(0.5), service="siding"),
    )
    names = {p.osm_id: (p.name_en, p.name_bn) for p in Place.objects.all()}
    assert set(names) == {"way/1", "way/2"} and names["way/1"][0].startswith("Rail bridge, ")
    assert names["way/2"] == ("Ghorashal Railway Bridge", "ঘোড়াশাল রেলওয়ে সেতু")


def test_the_pieces_of_a_long_bridge_are_one_place(org, track, tmp_path):
    segment, at = track
    step = 1.0 / float(segment.length_km)  # 1 km along the track
    load(tmp_path, *(bridge(n, at(0.4 + n * step), name="Jamuna Railway Bridge") for n in range(3)))
    assert [p.osm_id for p in Place.objects.all()] == ["way/0"]


def test_a_place_a_person_edited_or_hid_is_left_alone(org, track, tmp_path):
    actor = holder(org, "DEN1-CTG")
    _, at = track
    data = [crossing(1, at(0.3)), crossing(2, at(0.7))]
    load(tmp_path, *data)
    first, second = Place.objects.order_by("osm_id")
    services_edit.update_place(actor, first, name_en="Gate 12")
    services_edit.update_place(actor, second, active=False)
    report = load(tmp_path, *data)
    assert (report.created, report.updated, report.kept_by_hand) == (0, 0, 2)
    first.refresh_from_db()
    second.refresh_from_db()
    assert first.name_en == "Gate 12" and first.source == "MANUAL" and not second.active


def test_the_map_says_which_places_are_from_osm(org, track, tmp_path):
    _, at = track
    load(tmp_path, crossing(1, at(0.5)))
    assert places_layer(org)["features"][0]["properties"]["source"] == "OSM"
    assert found(place_detail(org, Place.objects.get().pk))["source"] == "OSM"


def test_the_command_reads_geojson_and_refuses_a_missing_file(org, track, tmp_path):
    _, at = track
    p = at(0.5)
    feature = {
        "type": "Feature", "properties": {"@id": "node/9", "railway": "level_crossing", "name": "Malibag Rail Gate"},
        "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]},
    }  # fmt: skip
    f = tmp_path / "p.geojson"
    f.write_text(json.dumps({"type": "FeatureCollection", "features": [feature]}))
    out = StringIO()
    call_command("import_osm_places", file=str(f), stdout=out)
    assert "'created': 1" in out.getvalue() and Place.objects.get().name_en == "Malibag Rail Gate"
    with pytest.raises(CommandError):
        call_command("import_osm_places", file=str(tmp_path / "none.json"))


def test_the_places_layer_reads_no_line_geometry(org, track, tmp_path, django_assert_num_queries):
    segment, at = track
    load(tmp_path, *(crossing(n, at(0.2 + n * 0.2)) for n in range(3)))
    code = segment.line.code
    with django_assert_num_queries(1) as seen:
        assert {f["properties"]["line"] for f in places_layer(org)["features"]} == {code}
    assert "geometry" not in seen.captured_queries[0]["sql"]
