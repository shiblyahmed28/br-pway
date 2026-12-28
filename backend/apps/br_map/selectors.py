# ruff: noqa: E501
"""br_map: the layers and details the map draws, as GeoJSON. Positions and track are public inside the organization
(everyone who may open the map); the numbers behind an office are shown only if the office is in the caller's scope."""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.db.models import Q
from django.utils import timezone

from apps.br_org import selectors as org_selectors
from apps.br_org.models import BrRoleProfile, Gang, Office
from apps.br_reports.models import MonthlyReturn
from apps.br_store.selectors_stock import StockFilters, stock_view, stores_in_reach
from core.accounts.models import User
from core.files.models import Attachment
from core.organizations.models import Organization
from core.rbac.selectors import has_permission

from .models import Jurisdiction, Place, RailLine, Station, TrackSegment

KINDS = ("lines", "segments", "stations", "offices", "places")
OWNER = "br_map.{}"  # the core attachment owner type of each kind: br_map.station, br_map.segment, ...


def _num(v: Any) -> float | None:
    return None if v is None else float(v)


def feature(geometry: dict[str, Any], **props: Any) -> dict[str, Any]:
    return {"type": "Feature", "geometry": geometry, "properties": props}


def point(lon: Any, lat: Any) -> dict[str, Any]:
    return {"type": "Point", "coordinates": [float(lon), float(lat)]}


def collection(features: list[dict[str, Any]]) -> dict[str, Any]:
    return {"type": "FeatureCollection", "features": features}


def lines_layer(org: Organization) -> dict[str, Any]:
    out = []
    for line in RailLine.objects.filter(organization=org).prefetch_related("segments"):
        length = sum((s.length_km for s in line.segments.all()), Decimal(0))
        out.append(
            feature(
                line.geometry, id=str(line.pk), code=line.code, name_bn=line.name_bn, name_en=line.name_en,
                gauge=line.gauge, track=line.track, traction=line.traction, mps_kmh=line.mps_kmh,
                length_km=_num(length), km_start=_num(line.km_start),
            )
        )  # fmt: skip
    return collection(out)


def _owner_of_segment(org: Organization) -> dict[Any, Office]:
    """The office whose range covers each segment's midpoint (rule 6)."""
    ranges: dict[Any, list[tuple[Decimal, Decimal, Office]]] = defaultdict(list)
    for j in Jurisdiction.objects.filter(organization=org).select_related("office"):
        ranges[j.line_id].append((j.km_from, j.km_to, j.office))
    out: dict[Any, Office] = {}
    for s in TrackSegment.objects.filter(organization=org):
        mid = (s.km_from + s.km_to) / 2
        for lo, hi, office in ranges.get(s.line_id, ()):
            if lo <= mid <= hi:
                out[s.pk] = office
                break
    return out


def segments_layer(org: Organization) -> dict[str, Any]:
    owners = _owner_of_segment(org)
    out = []
    for s in TrackSegment.objects.filter(organization=org).select_related("line", "from_station", "to_station"):
        office = owners.get(s.pk)
        out.append(
            feature(
                s.geometry, id=str(s.pk), line=s.line.code, seq=s.seq, gauge=s.gauge or s.line.gauge,
                track=s.track or s.line.track, mps_kmh=s.mps_kmh or s.line.mps_kmh, km_from=_num(s.km_from),
                km_to=_num(s.km_to), length_km=_num(s.length_km), from_station=s.from_station.code,
                to_station=s.to_station.code, office=office.key if office else "",
            )
        )  # fmt: skip
    return collection(out)


def stations_layer(org: Organization, hidden: bool = False) -> dict[str, Any]:
    return collection(
        [
            feature(
                point(s.lon, s.lat), id=str(s.pk), code=s.code, name_bn=s.name_bn, name_en=s.name_en, type=s.type,
                platforms=s.platforms, zone=s.zone, active=s.active,
            )
            for s in Station.objects.filter(organization=org, **({} if hidden else {"active": True}))
        ]
    )  # fmt: skip


def places_layer(org: Organization, hidden: bool = False) -> dict[str, Any]:
    places = Place.objects.filter(organization=org, **({} if hidden else {"active": True})).select_related("line")
    places = places.defer("line__geometry")  # a whole line's track, once per place: seconds for thousands of places
    return collection(
        [
            feature(
                point(p.lon, p.lat), id=str(p.pk), kind=p.kind, name_bn=p.name_bn, name_en=p.name_en,
                line=p.line.code if p.line else "", km=_num(p.km), active=p.active, source=p.source,
            )
            for p in places
        ]
    )  # fmt: skip


def office_points(org: Organization) -> dict[Any, tuple[float, float]]:
    stations = {s.code: (float(s.lon), float(s.lat)) for s in Station.objects.filter(organization=org)}
    out: dict[Any, tuple[float, float]] = {}
    for o in Office.objects.filter(organization=org):
        if o.lat is not None and o.lon is not None:
            out[o.pk] = (float(o.lon), float(o.lat))
        elif o.station_code in stations:
            out[o.pk] = stations[o.station_code]
    return out


def office_kpis(user: User, org: Organization) -> dict[str, dict[str, Any]]:
    """The numbers of the stores the caller may see (and nobody else's), keyed by office key."""
    stores = list(stores_in_reach(user, org))
    if not stores:
        return {}
    rows = stock_view(user, org, StockFilters(offices=[o.key for o in stores]))
    per: dict[str, dict[str, Any]] = {
        o.key: {"value": Decimal(0), "items": 0, "below_reorder": 0, "out_of_stock": 0} for o in stores
    }
    for r in rows:
        k = per[r["office"]]
        k["value"] += r["value"]
        k["items"] += 1
        k["below_reorder"] += int(r["below_reorder"])
        k["out_of_stock"] += int(r["out_of_stock"])
    last = timezone.localdate().replace(day=1) - timedelta(days=1)
    status = {
        m.office.key: m.status
        for m in MonthlyReturn.objects.filter(
            organization=org, office__in=stores, year=last.year, month=last.month
        ).select_related("office")
    }
    return {key: {**k, "value": float(k["value"]), "return_status": status.get(key, "")} for key, k in per.items()}


def offices_layer(user: User, org: Organization) -> dict[str, Any]:
    """Every office with a position: name, level and contacts for all; the KPIs only for offices in the caller's scope."""
    points = office_points(org)
    kpis = office_kpis(user, org)
    out = []
    offices = list(Office.objects.filter(organization=org).select_related("level"))
    by_pk = {o.pk: o for o in offices}

    def zone_of(office: Office) -> str:
        """The key of the zone office above this one (CE-E, CE-W), or empty for HQ."""
        node: Office | None = office
        for _ in range(8):  # the tree is five levels deep; the bound only guards a bad loop
            if node is None:
                return ""
            if node.level.code == "ZONE":
                return node.key
            node = by_pk.get(node.parent_id) if node.parent_id else None
        return ""

    for o in offices:
        if o.pk not in points:
            continue
        props: dict[str, Any] = {
            "id": str(o.pk), "key": o.key, "code": o.display_code, "name_bn": o.name_bn, "name_en": o.name_en,
            "level": o.level.code, "status": o.status, "phone": o.phone, "email": o.email,
            "in_scope": o.key in kpis, "zone": zone_of(o),
        }  # fmt: skip
        if o.key in kpis:
            props["kpi"] = kpis[o.key]
        out.append(feature(point(*points[o.pk]), **props))
    return collection(out)


def layer(user: User, org: Organization, kind: str, hidden: bool = False) -> dict[str, Any] | None:
    """`hidden` (for people who may edit the map) also lists the hidden stations and places."""
    if kind == "lines":
        return lines_layer(org)
    if kind == "segments":
        return segments_layer(org)
    if kind == "stations":
        return stations_layer(org, hidden)
    if kind == "places":
        return places_layer(org, hidden)
    if kind == "offices":
        return offices_layer(user, org)
    return None


# ---------------------------------------------------------------- details
def holders_of(office: Office, *, personal: bool = True, profile_ids: bool = False) -> list[dict[str, Any]]:
    """The people of an office's roles. `personal` off drops their own mobile and e-mail; `profile_ids` off drops the
    user id (D-BR-048 (19)): the name and the post always stay."""
    out = []
    for profile in BrRoleProfile.objects.filter(office=office).select_related("role").order_by("role__code"):
        for h in org_selectors.role_holders(profile.role):
            out.append(
                {
                    "post": profile.post,
                    "role": profile.role.code,
                    **{
                        k: h[k]
                        for k in ("name_bn", "name_en", "mobile", "email", "user_id", "acting")
                        if (personal or k not in ("mobile", "email")) and (profile_ids or k != "user_id")
                    },
                }
            )
    return out


def responsible(office: Office | None, profile_ids: bool = False) -> dict[str, Any] | None:
    """The store, its sub-division and division, each with the people who hold its roles; the store's gangs."""
    if office is None:
        return None
    chain: list[Office] = []
    seen: set[Any] = set()
    node: Office | None = office
    while node is not None and node.pk not in seen:
        seen.add(node.pk)
        chain.append(node)
        node = node.parent
    people = [
        {
            "office": o.key,
            "level": o.level.code,
            "name_bn": o.name_bn,
            "name_en": o.name_en,
            "holders": holders_of(o, profile_ids=profile_ids),
        }
        for o in chain
        if o.level.code in ("SSAEWAY", "SUBDIV", "DIV")
    ]
    gangs = list(Gang.objects.filter(office=office).values_list("number", flat=True))
    return {"office": office.key, "chain": people, "gangs": sorted(gangs)}


def attachments(org: Organization, kind: str, pk: Any) -> list[dict[str, Any]]:
    rows = Attachment.objects.filter(organization=org, owner_type=OWNER.format(kind), owner_id=pk)
    return [{"id": str(a.pk), "name": a.original_name, "content_type": a.content_type, "size": a.size} for a in rows]


def _office_by_jurisdiction(org: Organization, station: Station) -> Office | None:
    """A station that is no office's own station: the store whose jurisdiction range covers its km on a line (the
    mockup's "store of the adjacent segment", D-BR-063). The first line (by code) that gives an answer wins."""
    seg = (
        TrackSegment.objects.filter(organization=org)
        .filter(Q(from_station=station) | Q(to_station=station))
        .select_related("line")
        .order_by("line__code", "seq")
    )
    for s in seg:
        km = s.km_from if s.from_station_id == station.pk else s.km_to
        hit = (
            Jurisdiction.objects.filter(organization=org, line=s.line, km_from__lte=km, km_to__gte=km)
            .select_related("office")
            .order_by("km_from")
            .first()
        )
        if hit is not None and hit.office.warehouse_id is not None:
            return hit.office
    return None


def station_detail(org: Organization, code: str, profile_ids: bool = False) -> dict[str, Any] | None:
    s = Station.objects.filter(organization=org, code=code).first()
    if s is None:
        return None
    maintaining = Office.objects.filter(organization=org, station_code=s.code, warehouse__isnull=False).first()
    if maintaining is None:
        maintaining = _office_by_jurisdiction(org, s)
    lines = RailLine.objects.filter(organization=org, station_codes__contains=[s.code]).values_list("code", flat=True)
    return {
        "kind": "station", "active": s.active, "id": str(s.pk), "code": s.code, "name_bn": s.name_bn, "name_en": s.name_en, "type": s.type,
        "lat": float(s.lat), "lon": float(s.lon), "platforms": s.platforms, "elevation_m": _num(s.elevation_m),
        "address": s.address, "zone": s.zone, "details_bn": s.details_bn, "details_en": s.details_en,
        "lines": sorted(lines), "responsible": responsible(maintaining, profile_ids), "attachments": attachments(org, "station", s.pk),
    }  # fmt: skip


def segment_detail(org: Organization, pk: Any, profile_ids: bool = False) -> dict[str, Any] | None:
    s = (
        TrackSegment.objects.filter(organization=org, pk=pk)
        .select_related("line", "from_station", "to_station")
        .first()
    )
    if s is None:
        return None
    office = _owner_of_segment(org).get(s.pk)
    return {
        "kind": "segment", "id": str(s.pk), "line": {"code": s.line.code, "name_bn": s.line.name_bn, "name_en": s.line.name_en},
        "gauge": s.gauge or s.line.gauge, "track": s.track or s.line.track, "traction": s.line.traction,
        "mps_kmh": s.mps_kmh or s.line.mps_kmh, "length_km": float(s.length_km), "km_from": float(s.km_from),
        "km_to": float(s.km_to), "from_station": s.from_station.code, "to_station": s.to_station.code,
        "stations": s.line.station_codes, "responsible": responsible(office, profile_ids), "attachments": attachments(org, "segment", s.pk),
    }  # fmt: skip


def jurisdiction_gaps(line: RailLine) -> list[dict[str, float]]:
    """Stretches of the line (km) that no store looks after: the editor warns, saving is allowed (D-BR-052)."""
    length = line.segments.order_by("-seq").values_list("km_to", flat=True).first() or Decimal(0)
    gaps: list[dict[str, float]] = []
    at = Decimal(0)
    for j in line.jurisdictions.order_by("km_from"):
        if j.km_from > at:
            gaps.append({"km_from": float(at), "km_to": float(j.km_from)})
        at = max(at, j.km_to)
    if at < length:
        gaps.append({"km_from": float(at), "km_to": float(length)})
    return gaps


def line_detail(org: Organization, code: str) -> dict[str, Any] | None:
    line = RailLine.objects.filter(organization=org, code=code).first()
    if line is None:
        return None
    return {
        "kind": "line", "id": str(line.pk), "code": line.code, "name_bn": line.name_bn, "name_en": line.name_en,
        "gauge": line.gauge, "track": line.track, "traction": line.traction, "mps_kmh": line.mps_kmh,
        "stations": line.station_codes, "details_bn": line.details_bn, "details_en": line.details_en,
        "jurisdiction": [
            {"km_from": float(j.km_from), "km_to": float(j.km_to), "office": j.office.key, "auto": j.auto}
            for j in line.jurisdictions.select_related("office")
        ],
        "gaps": jurisdiction_gaps(line),
        "length_km": float(line.segments.order_by("-seq").values_list("km_to", flat=True).first() or 0),
        "stores": list(  # every store may get a range, also one without a position on the map
            Office.objects.filter(organization=org, level__is_store=True)
            .order_by("key")
            .values("key", "name_bn", "name_en")
        ),
        "attachments": attachments(org, "line", line.pk),
    }  # fmt: skip


def place_detail(org: Organization, pk: Any) -> dict[str, Any] | None:
    p = Place.objects.filter(organization=org, pk=pk).select_related("line").first()
    if p is None:
        return None
    return {
        "kind": "place", "active": p.active, "source": p.source, "id": str(p.pk), "place_kind": p.kind, "name_bn": p.name_bn, "name_en": p.name_en,
        "lat": float(p.lat), "lon": float(p.lon), "line": p.line.code if p.line else "", "km": _num(p.km),
        "details_bn": p.details_bn, "details_en": p.details_en, "attachments": attachments(org, "place", p.pk),
    }  # fmt: skip


def office_detail(user: User, org: Organization, pk: Any) -> dict[str, Any] | None:
    """An office popup: name, level, contacts and the people for everyone; the numbers only if it is in scope."""
    office = Office.objects.filter(organization=org, pk=pk).select_related("level", "parent").first()
    if office is None:
        return None
    kpis = office_kpis(user, org)
    can_manage_people = has_permission(user, org, "br.hrm.manage")
    out: dict[str, Any] = {
        "kind": "office", "id": str(office.pk), "key": office.key, "code": office.display_code,
        "name_bn": office.name_bn, "name_en": office.name_en, "level": office.level.code, "status": office.status,
        "phone": office.phone, "email": office.email, "in_scope": office.key in kpis,
        "holders": holders_of(
            office,
            personal=office.key in kpis or can_manage_people,
            profile_ids=can_manage_people,
        ),
        "gangs": sorted(Gang.objects.filter(office=office).values_list("number", flat=True)),
    }  # fmt: skip
    if office.key in kpis:
        out["kpi"] = kpis[office.key]
    return out


DEFAULT_LABEL_ZOOM = {"major": 6, "junction": 8, "all": 10}


def config(org: Organization) -> dict[str, Any]:
    """What the screen needs from the settings registry: the zoom levels of the labels (a bad value falls back)."""
    import json

    from core.settings_registry import selectors as settings_selectors

    zoom: dict[str, float] = dict(DEFAULT_LABEL_ZOOM)
    try:
        raw = json.loads(str(settings_selectors.get("br.map.label_min_zoom", org=org)))
        zoom.update({k: float(raw[k]) for k in zoom if isinstance(raw.get(k), int | float)})
    except (ValueError, TypeError, AttributeError):
        pass
    return {"label_min_zoom": zoom, "default_view": str(settings_selectors.get("br.map.default_view", org=org))}
