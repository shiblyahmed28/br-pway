"""Where map data comes from (docs/modules/br_map.md, adapter `MapSource`). A source gives stations and, for two
stations, the path of the track between them. The demo source draws straight lines; the OSM source follows the ways of
an OpenStreetMap export (HDX 'Bangladesh Railways' or Geofabrik) with a shortest path over their vertices."""

from __future__ import annotations

import heapq
import itertools
import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

Coord = tuple[float, float]  # (lon, lat), GeoJSON order
EARTH_KM = 6371.0
SKIP_SERVICE = {"yard", "siding", "spur", "crossover"}
GRID_DEG = 0.05  # snap index cell
SNAP_KM = 2.0  # a station further than this from any way is drawn straight


def haversine_km(a: Coord, b: Coord) -> float:
    lat1, lat2 = math.radians(a[1]), math.radians(b[1])
    dlat, dlon = lat2 - lat1, math.radians(b[0] - a[0])
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_KM * math.asin(math.sqrt(h))


def path_km(coords: list[Coord]) -> float:
    return sum(haversine_km(coords[i], coords[i + 1]) for i in range(len(coords) - 1))


@dataclass
class StationData:
    code: str
    name_en: str
    name_bn: str
    lon: float
    lat: float
    type: str = "REGULAR"
    osm_id: str = ""
    ref: str = ""  # a code found in the OSM data, to match by

    @property
    def point(self) -> Coord:
        return (self.lon, self.lat)


class MapSource(Protocol):
    name: str

    def stations(self) -> list[StationData]: ...

    def path(self, a: Coord, b: Coord) -> list[Coord]: ...


TYPE_OF = {"J": "JUNCTION", "R": "REGULAR", "B": "TERMINAL", "H": "HALT"}


class DemoSource:
    """docs/data/stations-demo.json: approximate positions and straight segments, for places without OSM data."""

    name = "DEMO"

    def __init__(self, path: Path) -> None:
        self.data = json.loads(Path(path).read_text(encoding="utf-8"))

    def stations(self) -> list[StationData]:
        return [
            StationData(
                s["code"], s["en"], s["bn"], float(s["lon"]), float(s["lat"]), TYPE_OF.get(s["type"], "REGULAR")
            )
            for s in self.data["stations"]
        ]

    def path(self, a: Coord, b: Coord) -> list[Coord]:
        return [a, b]

    def line_defs(self) -> list[dict[str, Any]]:
        return [
            {"code": x["id"], "name_en": x["name"], "name_bn": x["name"], "gauge": x["gauge"], "track": x["track"],
             "traction": x["traction"], "mps": x["mps"], "stations": x["stations"]}
            for x in self.data["lines"]
        ]  # fmt: skip


_STATION_WORDS = re.compile(
    r"\s+(?:railway|rail|train)?\s*(?:station|junction|junc|jn|halt|bypass)(?:\s+.*)?$"
)  # "Bogura Railway Station", "Abdulpur Junction": the place name is what is compared (D-BR-070)


def _norm(text: str) -> str:
    plain = re.sub(r"[^\w]+", " ", text.casefold()).strip()
    return _STATION_WORDS.sub("", plain).strip() or plain


@dataclass
class OsmSource:
    """An OSM GeoJSON export. `railway=rail` ways of the main lines make the graph; `railway=station` points are the
    stations. Nothing is fetched: the file is read from disk."""

    name = "OSM"
    ways: list[list[Coord]] = field(default_factory=list)
    points: list[StationData] = field(default_factory=list)
    way_ids: list[str] = field(default_factory=list)
    _adj: dict[Coord, list[tuple[Coord, float]]] = field(default_factory=dict)

    @classmethod
    def load(cls, railways: Path, stations: Path | None = None) -> OsmSource:
        src = cls()
        for feature in _features(railways):
            src._take(feature)
        if stations is not None:
            for feature in _features(stations):
                src._take(feature)
        src._build()
        return src

    def _take(self, feature: dict[str, Any]) -> None:
        props = feature.get("properties") or {}
        geom = feature.get("geometry") or {}
        railway = props.get("railway")
        kind = geom.get("type")
        if railway == "rail" and kind in ("LineString", "MultiLineString"):
            if props.get("service") in SKIP_SERVICE or props.get("usage") in ("industrial", "military", "tourism"):
                return
            lines = [geom["coordinates"]] if kind == "LineString" else geom["coordinates"]
            for coords in lines:
                self.ways.append([(round(c[0], 6), round(c[1], 6)) for c in coords])
                self.way_ids.append(str(props.get("osm_id") or props.get("@id") or feature.get("id") or ""))
        elif railway in ("station", "halt") and kind in ("Point", "Polygon", "MultiPolygon"):
            lon, lat = _centre(geom)
            en = props.get("name:en") or props.get("name") or ""
            bn = props.get("name:bn") or props.get("name") or en
            if not (en or bn):
                return
            osm_id = str(props.get("osm_id") or props.get("@id") or feature.get("id") or "")
            ref = str(props.get("ref") or props.get("railway:ref") or props.get("station:ref") or "")
            self.points.append(
                StationData(ref or "", en, bn, lon, lat, "HALT" if railway == "halt" else "REGULAR", osm_id, ref)
            )

    def _build(self) -> None:
        adj: dict[Coord, list[tuple[Coord, float]]] = defaultdict(list)
        for way in self.ways:
            for a, b in itertools.pairwise(way):
                if a == b:
                    continue
                w = haversine_km(a, b)
                adj[a].append((b, w))
                adj[b].append((a, w))
        self._adj = dict(adj)
        self._nodes = list(self._adj)
        self._grid: dict[tuple[int, int], list[Coord]] = defaultdict(list)  # nodes by 0.05 degree cell
        for n in self._nodes:
            self._grid[(int(n[0] // GRID_DEG), int(n[1] // GRID_DEG))].append(n)

    def stations(self) -> list[StationData]:
        return self.points

    def _snap(self, p: Coord) -> Coord | None:
        best, best_d = None, 1e18
        k = math.cos(math.radians(p[1]))
        reach = int(SNAP_KM / (GRID_DEG * 111.0 * max(k, 0.2))) + 1  # cells that can hold a node within SNAP_KM
        cx, cy = int(p[0] // GRID_DEG), int(p[1] // GRID_DEG)
        for n in (
            n
            for dx in range(-reach, reach + 1)
            for dy in range(-reach, reach + 1)
            for n in self._grid.get((cx + dx, cy + dy), ())
        ):
            d = (n[0] - p[0]) ** 2 * k * k + (n[1] - p[1]) ** 2
            if d < best_d:
                best, best_d = n, d
        if best is None or haversine_km(p, best) > SNAP_KM:
            return None
        return best

    def path(self, a: Coord, b: Coord) -> list[Coord]:
        start, goal = self._snap(a), self._snap(b)
        if start is None or goal is None:
            return [a, b]
        found = self._shortest(start, goal)
        return [a, *found, b] if found else [a, b]

    def _shortest(self, start: Coord, goal: Coord) -> list[Coord] | None:
        dist: dict[Coord, float] = {start: 0.0}
        prev: dict[Coord, Coord] = {}
        heap: list[tuple[float, Coord]] = [(0.0, start)]
        while heap:
            d, node = heapq.heappop(heap)
            if node == goal:
                out = [node]
                while node in prev:
                    node = prev[node]
                    out.append(node)
                return out[::-1]
            if d > dist.get(node, 1e18):
                continue
            for nxt, w in self._adj.get(node, ()):
                nd = d + w
                if nd < dist.get(nxt, 1e18):
                    dist[nxt], prev[nxt] = nd, node
                    heapq.heappush(heap, (nd, nxt))
        return None

    def match_name(self, name: str) -> StationData | None:
        key = _norm(name)
        for s in self.points:
            if key and key in (_norm(s.name_en), _norm(s.name_bn)):
                return s
        return None


def _features(path: Path) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return list(data["features"]) if data.get("type") == "FeatureCollection" else [data]


def _centre(geom: dict[str, Any]) -> Coord:
    if geom["type"] == "Point":
        c = geom["coordinates"]
        return (float(c[0]), float(c[1]))
    ring = geom["coordinates"][0] if geom["type"] == "Polygon" else geom["coordinates"][0][0]
    return (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))
