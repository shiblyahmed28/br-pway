"""br_map: importing the network and giving each stretch of track to the nearest store (docs/modules/br_map.md).
Everything is idempotent: a second import updates rows by code and never duplicates."""

from __future__ import annotations

import itertools
import json
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.db import transaction

from apps.br_org import services as org_services
from apps.br_org import services_hrm as org_services_hrm
from apps.br_org.models import Office, Section
from core.organizations.models import Organization

from .models import Jurisdiction, RailLine, Source, Station, TrackSegment
from .sources import Coord, DemoSource, MapSource, OsmSource, StationData, haversine_km, path_km

DATA = Path(__file__).resolve().parent / "data"  # a copy of docs/data/ (a test keeps them equal)
DEMO_FILE = DATA / "stations-demo.json"
LINES_FILE = DATA / "lines-define.json"
KM = Decimal("0.001")


@dataclass
class ImportReport:
    source: str
    stations_created: int = 0
    stations_updated: int = 0
    lines: int = 0
    segments: int = 0
    jurisdictions: int = 0
    sections_linked: int = 0
    unmatched_osm: list[str] = field(default_factory=list)  # OSM stations with no station of ours
    unmatched_codes: list[str] = field(default_factory=list)  # codes in a line definition with no station
    straight_segments: int = 0  # stretches drawn straight because no path was found

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def _dec(v: float, places: str = "0.001") -> Decimal:
    return Decimal(str(round(v, 6))).quantize(Decimal(places))


# ---------------------------------------------------------------- stations
def _upsert_station(org: Organization, s: StationData, source: str) -> bool:
    if (
        source == Source.DEMO
        and Station.objects.filter(organization=org, code=s.code).exclude(source=Source.DEMO).exists()
    ):
        return False  # the demo file never overwrites a station that came from OSM or was edited by hand
    _, created = Station.objects.update_or_create(
        organization=org,
        code=s.code,
        defaults={
            "name_en": s.name_en, "name_bn": s.name_bn, "type": s.type, "lat": _dec(s.lat, "0.000001"),
            "lon": _dec(s.lon, "0.000001"), "osm_id": s.osm_id, "source": source,
        },
    )  # fmt: skip
    return created


def _match_osm(org: Organization, source: OsmSource, report: ImportReport) -> None:
    """Our stations take the position and id of the OSM station with their code or name; the rest are reported. With
    no stations yet, the OSM stations become the stations."""
    ours = list(Station.objects.filter(organization=org))
    if not ours:
        for p in source.stations():
            p.code = p.code or f"OSM{p.osm_id}"
            created = _upsert_station(org, p, Source.OSM)
            report.stations_created += int(created)
            report.stations_updated += int(not created)
        return
    by_ref = {p.ref: p for p in source.stations() if p.ref}
    matched: set[int] = set()
    for station in ours:
        hit = by_ref.get(station.code) or source.match_name(station.name_en) or source.match_name(station.name_bn)
        if hit is None:
            continue
        matched.add(id(hit))
        station.lat, station.lon = _dec(hit.lat, "0.000001"), _dec(hit.lon, "0.000001")
        station.osm_id, station.source = hit.osm_id, Source.OSM
        station.save(update_fields=["lat", "lon", "osm_id", "source", "updated_at"])
        report.stations_updated += 1
    report.unmatched_osm = sorted(p.name_en or p.name_bn for p in source.stations() if id(p) not in matched)


# ---------------------------------------------------------------- lines and segments
def load_line_defs(path: Path = LINES_FILE) -> list[dict[str, Any]]:
    return list(json.loads(Path(path).read_text(encoding="utf-8"))["lines"])


def _join(parts: list[list[Coord]]) -> list[Coord]:
    out: list[Coord] = []
    for part in parts:
        out.extend(part[1:] if out and part and out[-1] == part[0] else part)
    return out


def _midpoint(coords: list[Coord]) -> Coord:
    half, run = path_km(coords) / 2, 0.0
    for a, b in itertools.pairwise(coords):
        step = haversine_km(a, b)
        if run + step >= half and step > 0:
            t = (half - run) / step
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        run += step
    return coords[0]


def _build_line(org: Organization, source: MapSource, d: dict[str, Any], report: ImportReport) -> RailLine | None:
    stations = {s.code: s for s in Station.objects.filter(organization=org, code__in=d["stations"])}
    codes = [c for c in d["stations"] if c in stations]
    report.unmatched_codes += [c for c in d["stations"] if c not in stations]
    if len(codes) < 2:
        return None
    parts: list[list[Coord]] = []
    rows: list[tuple[Station, Station, list[Coord], float]] = []
    for a, b in itertools.pairwise(codes):
        sa, sb = stations[a], stations[b]
        pa, pb = (float(sa.lon), float(sa.lat)), (float(sb.lon), float(sb.lat))
        coords = source.path(pa, pb)
        report.straight_segments += int(len(coords) <= 2)
        parts.append(coords)
        rows.append((sa, sb, coords, path_km(coords)))
    existing = RailLine.objects.filter(organization=org, code=d["code"]).first()
    geometry = {"type": "LineString", "coordinates": [list(c) for c in _join(parts)]}
    if existing is not None and existing.source != source.name:
        if source.name == Source.DEMO:
            return existing  # edited by hand or from OSM: the demo file leaves it and its segments alone
        if existing.source == Source.MANUAL:  # an OSM import brings the track, not back the edited details
            existing.geometry, existing.station_codes = geometry, codes
            existing.save(update_fields=["geometry", "station_codes", "updated_at"])
            return _build_segments(existing, org, rows, report)
    line, _ = RailLine.objects.update_or_create(
        organization=org,
        code=d["code"],
        defaults={
            "name_en": d["name_en"], "name_bn": d.get("name_bn") or d["name_en"], "gauge": d["gauge"],
            "track": d.get("track", "S"), "traction": d.get("traction", ""), "mps_kmh": d.get("mps"),
            "geometry": geometry,
            "station_codes": codes, "source": source.name,
        },
    )  # fmt: skip
    return _build_segments(line, org, rows, report)


def _build_segments(
    line: RailLine, org: Organization, rows: list[tuple[Station, Station, list[Coord], float]], report: ImportReport
) -> RailLine:
    km = Decimal(0)
    for seq, (sa, sb, coords, length) in enumerate(rows):
        end = km + _dec(length)
        TrackSegment.objects.update_or_create(
            line=line,
            seq=seq,
            defaults={
                "organization": org, "from_station": sa, "to_station": sb, "km_from": km, "km_to": end,
                "geometry": {"type": "LineString", "coordinates": [list(c) for c in coords]}, "length_km": end - km,
            },
        )  # fmt: skip
        km = end
    TrackSegment.objects.filter(line=line, seq__gte=len(rows)).delete()  # the line got shorter
    report.lines += 1
    report.segments += len(rows)
    return line


def _import(source: MapSource, defs: list[dict[str, Any]]) -> ImportReport:
    org = org_services.br_organization()
    report = ImportReport(source.name)
    with transaction.atomic():
        if isinstance(source, OsmSource):
            _match_osm(org, source, report)
        else:
            for s in source.stations():
                created = _upsert_station(org, s, Source.DEMO)
                report.stations_created += int(created)
                report.stations_updated += int(not created)
        for d in defs:
            _build_line(org, source, d, report)
        report.jurisdictions, report.sections_linked = seed_jurisdictions(org)
    return report


def import_demo_map(path: Path = DEMO_FILE) -> ImportReport:
    """`docs/data/stations-demo.json`: every station and every line of the demo file with straight segments."""
    source = DemoSource(path)
    return _import(source, source.line_defs())


def import_osm(railways: Path, stations: Path | None = None, lines_file: Path = LINES_FILE) -> ImportReport:
    """An OSM export: the ways give the track, the stations are matched to ours by code or name, the lines are those
    of `lines-define.json` (station sequences) joined along the ways."""
    return _import(OsmSource.load(railways, stations), load_line_defs(lines_file))


# ---------------------------------------------------------------- jurisdiction
def office_positions(org: Organization) -> dict[Any, Coord]:
    """Where each store is: its own lat/lon when set, else the station its `station_code` names."""
    stations = {s.code: (float(s.lon), float(s.lat)) for s in Station.objects.filter(organization=org)}
    out: dict[Any, Coord] = {}
    for o in Office.objects.filter(organization=org, warehouse__isnull=False):
        if o.lat is not None and o.lon is not None:
            out[o.pk] = (float(o.lon), float(o.lat))
        elif o.station_code in stations:
            out[o.pk] = stations[o.station_code]
    return out


def seed_jurisdictions(org: Organization) -> tuple[int, int]:
    """For each segment the nearest store (to its midpoint) looks after it; neighbours with the same store merge into
    one km range. Rows made by hand (`auto=False`) are kept and their km ranges are not overwritten. Then the stores'
    sections that overlap a range are linked to its line. Returns (ranges, sections linked)."""
    positions = office_positions(org)
    if not positions:
        return 0, 0
    made = 0
    for line in RailLine.objects.select_for_update().filter(organization=org):  # one writer per line
        Jurisdiction.objects.filter(line=line, auto=True).delete()
        manual = list(Jurisdiction.objects.filter(line=line, auto=False))
        current: list[Any] = []  # [office, km_from, km_to]
        for seg in line.segments.all():
            mid = _midpoint([(c[0], c[1]) for c in seg.geometry["coordinates"]])
            office = min(positions, key=lambda k: haversine_km(mid, positions[k]))
            for lo, hi in _free_pieces(seg.km_from, seg.km_to, manual):
                if current and current[0] == office and current[2] == lo:
                    current[2] = hi
                else:
                    if current:
                        _save_range(org, line, current)
                        made += 1
                    current = [office, lo, hi]
        if current:
            _save_range(org, line, current)
            made += 1
    return made, _link_sections(org)


def _free_pieces(lo: Decimal, hi: Decimal, manual: list[Jurisdiction]) -> list[tuple[Decimal, Decimal]]:
    """The parts of lo..hi that no hand-made range covers, so an auto range never overlaps one."""
    pieces = [(lo, hi)]
    for m in sorted(manual, key=lambda j: j.km_from):
        nxt: list[tuple[Decimal, Decimal]] = []
        for a, b in pieces:
            if m.km_to <= a or m.km_from >= b:
                nxt.append((a, b))
                continue
            if m.km_from > a:
                nxt.append((a, m.km_from))
            if m.km_to < b:
                nxt.append((m.km_to, b))
        pieces = nxt
    return pieces


def _save_range(org: Organization, line: RailLine, r: list[Any]) -> None:
    Jurisdiction.objects.create(organization=org, line=line, office_id=r[0], km_from=r[1], km_to=r[2])


def _link_sections(org: Organization) -> int:
    linked = 0
    for section in Section.objects.filter(
        organization=org, line__isnull=True, km_from__isnull=False, km_to__isnull=False
    ):
        hit = (
            Jurisdiction.objects.filter(
                organization=org, office=section.office, km_from__lte=section.km_to, km_to__gte=section.km_from
            )
            .order_by("km_from")
            .first()
        )
        if hit is not None:
            org_services_hrm.link_section_to_line(section, hit.line)
            linked += 1
    return linked
