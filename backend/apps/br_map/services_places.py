"""br_map: level crossings and rail bridges from OpenStreetMap (D-BR-083). Reads an Overpass answer (`out geom`) or a
GeoJSON export from disk; nothing is fetched. A place is marked `source=OSM` until a person edits it: the edit makes it
MANUAL, and a later import then leaves it alone (also when it was hidden)."""

from __future__ import annotations

import itertools
import json
import math
import re
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.db import transaction

from apps.br_org import services as org_services
from core.organizations.models import Organization

from .models import Place, PlaceKind, Source, TrackSegment
from .services import _dec, _midpoint
from .sources import SKIP_SERVICE, Coord, haversine_km

NEAR_TRACK_KM = 0.1  # further from every mapped line: not ours (a siding, an old or foreign line)
SAME_PLACE_KM = {PlaceKind.LEVEL_CROSSING: 0.04, PlaceKind.BRIDGE: 0.1}  # OSM has one per track of a double line
ONE_BRIDGE_KM = 15.0  # a long bridge is drawn in pieces that carry one name (Padma, Jamuna)
CELL = 0.01  # degrees, about 1 km: wider than every distance above
KIND_BN = {PlaceKind.LEVEL_CROSSING: "লেভেল ক্রসিং", PlaceKind.BRIDGE: "রেল সেতু"}
KIND_EN = {PlaceKind.LEVEL_CROSSING: "Level crossing", PlaceKind.BRIDGE: "Rail bridge"}
_BRIDGE_NAME = re.compile(r"bridge|viaduct|culvert|সেতু|ব্রিজ|ব্রীজ|কালভার্ট", re.IGNORECASE)
_BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


@dataclass
class Found:
    kind: PlaceKind
    osm_id: str
    at: Coord
    name_en: str = ""
    name_bn: str = ""


@dataclass
class PlaceReport:
    read: int = 0
    off_line: int = 0  # not beside a mapped line
    merged: int = 0  # the same place on a parallel track
    kept_by_hand: int = 0  # a person entered or edited this place: left alone
    created: int = 0
    updated: int = 0

    def as_dict(self) -> dict[str, int]:
        return self.__dict__.copy()


# ---------------------------------------------------------------- reading
def _elements(path: Path) -> Iterator[tuple[str, dict[str, Any], list[Coord]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    for e in data.get("elements", []):  # Overpass
        points = e["geometry"] if e.get("type") == "way" else [e]
        yield f"{e['type']}/{e['id']}", e.get("tags") or {}, [(p["lon"], p["lat"]) for p in points]
    for f in data.get("features", []):  # GeoJSON
        props, geom = f.get("properties") or {}, f.get("geometry") or {}
        coords = [geom["coordinates"]] if geom.get("type") == "Point" else geom.get("coordinates") or []
        if geom.get("type") in ("Point", "LineString"):
            osm_id = str(props.get("@id") or props.get("osm_id") or f.get("id") or "")
            yield osm_id, props, [(c[0], c[1]) for c in coords]


def _names(kind: PlaceKind, tags: dict[str, Any]) -> tuple[str, str]:
    """(English, Bangla). The `name` of a bridge way is often the name of the railway; only a bridge's name is used."""
    found = [str(tags.get(k) or "").strip() for k in ("bridge:name:en", "name:en", "bridge:name:bn", "name:bn")]
    plain = [str(tags.get(k) or "").strip() for k in ("bridge:name", "name")]
    if kind == PlaceKind.BRIDGE:
        found = [n if _BRIDGE_NAME.search(n) else "" for n in found]
        plain = [n if _BRIDGE_NAME.search(n) else "" for n in plain]
    any_name = plain[0] or plain[1]
    return found[0] or found[1] or any_name, found[2] or found[3] or any_name


def read_places(path: Path) -> list[Found]:
    out = []
    for osm_id, tags, coords in _elements(path):
        if not osm_id or not coords:
            continue
        if tags.get("railway") == "level_crossing" and len(coords) == 1:
            kind = PlaceKind.LEVEL_CROSSING
        elif tags.get("railway") == "rail" and tags.get("bridge") not in (None, "no") and len(coords) > 1:
            if tags.get("service") in SKIP_SERVICE:
                continue
            kind = PlaceKind.BRIDGE
        else:
            continue
        out.append(Found(kind, osm_id, coords[0] if len(coords) == 1 else _midpoint(coords), *_names(kind, tags)))
    return sorted(out, key=lambda f: (f.kind, len(f.osm_id), f.osm_id))  # the same order, so the same one is kept


# ---------------------------------------------------------------- where on the line
def _cell(p: Coord) -> tuple[int, int]:
    return math.floor(p[0] / CELL), math.floor(p[1] / CELL)


def _around(p: Coord) -> Iterator[tuple[int, int]]:
    x, y = _cell(p)
    return ((x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))


def _foot(p: Coord, a: Coord, b: Coord) -> tuple[float, float]:
    """(km from p to the edge a-b, share of the edge at the nearest point)."""
    k = math.cos(math.radians(p[1]))
    ax, ay, bx, by = (a[0] - p[0]) * k, a[1] - p[1], (b[0] - p[0]) * k, b[1] - p[1]
    dx, dy = bx - ax, by - ay
    size = dx * dx + dy * dy
    t = 0.0 if size == 0 else min(1.0, max(0.0, -(ax * dx + ay * dy) / size))
    return haversine_km(p, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))), t


class Track:
    """The mapped segments, to find the line and km beside a point."""

    def __init__(self, org: Organization) -> None:
        self.grid: dict[tuple[int, int], list[tuple[Coord, Coord, float, float, TrackSegment]]] = defaultdict(list)
        rows = TrackSegment.objects.filter(organization=org).select_related("line", "from_station", "to_station")
        for s in rows.order_by("line__code", "seq"):
            coords: list[Coord] = [(c[0], c[1]) for c in s.geometry.get("coordinates", [])]
            lengths = [haversine_km(a, b) for a, b in itertools.pairwise(coords)]
            total, done = sum(lengths) or 1.0, 0.0
            for a, b, length in zip(coords, coords[1:], lengths, strict=False):
                edge = (a, b, done / total, length / total, s)
                (x0, y0), (x1, y1) = _cell((min(a[0], b[0]), min(a[1], b[1]))), _cell(
                    (max(a[0], b[0]), max(a[1], b[1]))
                )
                for x in range(x0, x1 + 1):
                    for y in range(y0, y1 + 1):
                        self.grid[(x, y)].append(edge)
                done += length

    def beside(self, p: Coord) -> tuple[TrackSegment, float] | None:
        best: tuple[float, TrackSegment, float] | None = None
        for cell in _around(p):
            for a, b, start, share, segment in self.grid.get(cell, ()):
                away, t = _foot(p, a, b)
                if away <= NEAR_TRACK_KM and (best is None or away < best[0] - 1e-9):
                    best = (away, segment, start + t * share)
        if best is None:
            return None
        _, segment, share = best
        return segment, float(segment.km_from) + share * float(segment.km_to - segment.km_from)


class Nearby:
    """Points by cell, to ask if one of the same kind is close."""

    def __init__(self) -> None:
        self.grid: dict[tuple[Any, int, int], list[tuple[Coord, Any]]] = defaultdict(list)

    def add(self, kind: Any, p: Coord, value: Any) -> None:
        self.grid[(kind, *_cell(p))].append((p, value))

    def find(self, kind: PlaceKind, p: Coord) -> Any | None:
        for cell in _around(p):
            for q, value in self.grid.get((kind, *cell), ()):
                if haversine_km(p, q) <= SAME_PLACE_KM[kind]:
                    return value
        return None


# ---------------------------------------------------------------- saving
def _label(kind: PlaceKind, segment: TrackSegment, km: float) -> tuple[str, str]:
    a, b = segment.from_station, segment.to_station
    return (
        f"{KIND_EN[kind]}, {a.name_en} - {b.name_en}, km {km:.1f}"[:150],
        f"{KIND_BN[kind]}, {a.name_bn} - {b.name_bn}, কিমি {f'{km:.1f}'.translate(_BN_DIGITS)}"[:150],
    )


@transaction.atomic
def import_osm_places(path: Path) -> PlaceReport:
    """Level crossings and rail bridges beside the mapped lines. Safe to run again: matched by OSM id."""
    org = org_services.br_organization()
    report, track = PlaceReport(), Track(org)
    by_hand, kept = Nearby(), Nearby()
    ours: dict[str, Place] = {}
    hand_ids = set()
    for place in Place.objects.filter(organization=org):
        if place.source == Source.OSM:
            ours[place.osm_id] = place
        else:
            by_hand.add(place.kind, (float(place.lon), float(place.lat)), place)
            hand_ids.add(place.osm_id)
    chosen: list[tuple[Found, TrackSegment, float]] = []
    bridges: dict[str, Coord] = {}
    for found in read_places(path):
        report.read += 1
        where = track.beside(found.at)
        if where is None:
            report.off_line += 1
        elif (twin := kept.find(found.kind, found.at)) is not None:
            report.merged += 1
            if not twin.name_en:
                twin.name_en, twin.name_bn = found.name_en, found.name_bn
        elif found.name_en in bridges and haversine_km(found.at, bridges[found.name_en]) <= ONE_BRIDGE_KM:
            report.merged += 1
        elif found.osm_id in hand_ids or by_hand.find(found.kind, found.at) is not None:
            report.kept_by_hand += 1
        else:
            kept.add(found.kind, found.at, found)
            if found.kind == PlaceKind.BRIDGE and found.name_en:
                bridges[found.name_en] = found.at
            chosen.append((found, *where))
    fresh = []
    for found, segment, km in chosen:
        name_en, name_bn = _label(found.kind, segment, km)
        place = ours.get(found.osm_id) or Place(organization=org, osm_id=found.osm_id, source=Source.OSM)
        place.kind, place.line, place.km = found.kind, segment.line, _dec(km)
        place.name_en, place.name_bn = found.name_en[:150] or name_en, found.name_bn[:150] or name_bn
        place.lon, place.lat = _dec(found.at[0], "0.000001"), _dec(found.at[1], "0.000001")
        if found.osm_id in ours:
            place.save()
            report.updated += 1
        else:
            fresh.append(place)
    Place.objects.bulk_create(fresh, batch_size=500)
    report.created = len(fresh)
    return report
