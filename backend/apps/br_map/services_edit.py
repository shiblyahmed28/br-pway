"""br_map: editing the details of the network (8.4). Every change is audited (`br_map.<kind>.<verb>`) and raises the
event `br.map.edited` (admin copy). Geometry is never edited here; the import owns it."""

from __future__ import annotations

import itertools
from decimal import Decimal
from typing import Any

from django.db import transaction

from apps.br_comms.notify import services as notify
from apps.br_org.models import Office
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import ValidationFailed
from core.organizations.models import Organization

from .models import Gauge, Jurisdiction, Place, PlaceKind, RailLine, Source, Station, StationType, Track, TrackSegment

STATION_FIELDS = (
    "name_bn",
    "name_en",
    "type",
    "platforms",
    "elevation_m",
    "address",
    "zone",
    "details_bn",
    "details_en",
    "active",
)
LINE_FIELDS = ("name_bn", "name_en", "gauge", "track", "traction", "mps_kmh", "details_bn", "details_en")
SEGMENT_FIELDS = ("gauge", "track", "mps_kmh")
PLACE_FIELDS = ("kind", "name_bn", "name_en", "lat", "lon", "line", "km", "details_bn", "details_en", "active")
TEXT_REQUIRED = ("name_bn", "name_en")


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def _snap(obj: Any, fields: tuple[str, ...]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in fields:
        value = getattr(obj, obj._meta.get_field(name).attname)
        out[name] = str(value) if isinstance(value, Decimal) else value
    return out


def _check_choice(field: str, value: Any, choices: Any, blank: bool = False) -> None:
    if blank and value in ("", None):
        return
    if value not in dict(choices.choices):
        raise _invalid(field, f"{field} is not a valid choice.", "নির্বাচন সঠিক নয়।", "choice")


def _check_fields(changes: dict[str, Any], allowed: tuple[str, ...]) -> None:
    unknown = set(changes) - set(allowed)
    if unknown:
        raise _invalid(
            "fields", f"These fields cannot be changed here: {', '.join(sorted(unknown))}.",
            "এই ঘরগুলো এখানে পরিবর্তন করা যায় না।", "read_only",
        )  # fmt: skip
    for name in TEXT_REQUIRED:
        if name in changes and not str(changes[name]).strip():
            raise _invalid(name, "The name cannot be empty.", "নাম খালি রাখা যাবে না।", "blank")


def _check_geo(lat: Any, lon: Any) -> None:
    if lat is None or lon is None or not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
        raise _invalid("lat", "Latitude or longitude is out of range.", "অক্ষাংশ বা দ্রাঘিমাংশ সীমার বাইরে।", "range")


def _check_values(changes: dict[str, Any]) -> None:
    if "type" in changes:
        _check_choice("type", changes["type"], StationType)
    if "gauge" in changes:
        _check_choice("gauge", changes["gauge"], Gauge, blank=True)
    if "track" in changes:
        _check_choice("track", changes["track"], Track, blank=True)
    if "kind" in changes:
        _check_choice("kind", changes["kind"], PlaceKind)
    for name in ("platforms", "mps_kmh"):
        if changes.get(name) is not None and changes[name] < 0:
            raise _invalid(name, f"{name} cannot be negative.", "ঋণাত্মক হতে পারে না।", "range")


def _done(
    actor: User, org: Organization, action: str, obj: Any, before: dict[str, Any], after: dict[str, Any], label: str
) -> None:
    audit.record(actor, action, obj, audit.diff(before, after), organization=org)
    notify.emit(
        "br.map.edited", actor=actor, ref=(type(obj).__name__.lower(), str(obj.pk)),
        context={"action": action, "name": label},
    )  # fmt: skip


def _apply(obj: Any, fields: tuple[str, ...], changes: dict[str, Any], actor: User) -> None:
    for name, value in changes.items():
        setattr(obj, name, value.strip() if isinstance(value, str) else value)
    if hasattr(obj, "source"):
        obj.source = Source.MANUAL  # a re-import from the demo file must not undo this
    obj.updated_by = actor
    obj.save()


def _station_not_in_use(station: Station) -> None:
    """A station that a line runs through, or that a store is named after, cannot be hidden (D-BR-048 (20))."""
    used = RailLine.objects.filter(organization=station.organization, station_codes__contains=[station.code]).exists()
    used = used or Office.objects.filter(organization=station.organization, station_code=station.code).exists()
    if used:
        raise _invalid(
            "active",
            "This station is used by a line or an office, so it cannot be hidden.",
            "স্টেশনটি কোনো লাইন বা অফিসে ব্যবহৃত, তাই লুকানো যাবে না।",
            "in_use",
        )


@transaction.atomic
def update_station(actor: User, station: Station, **changes: Any) -> Station:
    _check_fields(changes, STATION_FIELDS)
    _check_values(changes)
    if changes.get("active") is False:
        _station_not_in_use(station)
    before = _snap(station, STATION_FIELDS)
    _apply(station, STATION_FIELDS, changes, actor)
    _done(
        actor,
        station.organization,
        "br_map.station.updated",
        station,
        before,
        _snap(station, STATION_FIELDS),
        station.code,
    )
    return station


@transaction.atomic
def update_line(actor: User, line: RailLine, **changes: Any) -> RailLine:
    _check_fields(changes, LINE_FIELDS)
    _check_values(changes)
    if changes.get("gauge") == "" or changes.get("track") == "":
        raise _invalid("gauge", "A line needs a gauge and a track type.", "লাইনের গেজ ও ধরন লাগবে।", "blank")
    before = _snap(line, LINE_FIELDS)
    _apply(line, LINE_FIELDS, changes, actor)
    _done(actor, line.organization, "br_map.line.updated", line, before, _snap(line, LINE_FIELDS), line.code)
    return line


@transaction.atomic
def update_segment(actor: User, segment: TrackSegment, **changes: Any) -> TrackSegment:
    """Gauge, track type and speed of one stretch; blank means the line's value."""
    _check_fields(changes, SEGMENT_FIELDS)
    _check_values(changes)
    before = _snap(segment, SEGMENT_FIELDS)
    _apply(segment, SEGMENT_FIELDS, changes, actor)
    label = f"{segment.line.code}/{segment.seq}"
    _done(actor, segment.organization, "br_map.segment.updated", segment, before, _snap(segment, SEGMENT_FIELDS), label)
    return segment


@transaction.atomic
def save_segment(actor: User, segment: TrackSegment, **data: Any) -> TrackSegment:
    """The track drawer's save: `ranges` and `line` (the line's details) beside the segment's own fields. All or
    nothing: a refused field leaves the ranges as they were."""
    ranges, line = data.pop("ranges", None), data.pop("line", None)
    if ranges is not None:
        set_jurisdiction(actor, segment.line, ranges)
    if line:
        update_line(actor, segment.line, **line)
    if data:
        update_segment(actor, segment, **data)
    return segment


def _line_for(org: Organization, changes: dict[str, Any]) -> None:
    code = changes.get("line")
    if code in (None, ""):
        changes["line"] = None
        return
    found = RailLine.objects.filter(organization=org, code=code).first()
    if found is None:
        raise _invalid("line", "The line was not found.", "লাইন পাওয়া যায়নি।", "not_found")
    changes["line"] = found


@transaction.atomic
def create_place(actor: User, org: Organization, **data: Any) -> Place:
    """A point place (bridge, level crossing, workshop...) put on the map by clicking it."""
    _check_fields(data, PLACE_FIELDS)
    _check_values(data)
    _check_geo(data.get("lat"), data.get("lon"))
    for name in TEXT_REQUIRED:
        if not str(data.get(name, "")).strip():
            raise _invalid(name, "The name cannot be empty.", "নাম খালি রাখা যাবে না।", "blank")
    _line_for(org, data)
    place = Place.objects.create(
        organization=org,
        created_by=actor,
        updated_by=actor,
        **{k: v.strip() if isinstance(v, str) else v for k, v in data.items()},
    )
    _done(actor, org, "br_map.place.created", place, {}, _snap(place, PLACE_FIELDS), place.name_en)
    return place


@transaction.atomic
def update_place(actor: User, place: Place, **changes: Any) -> Place:
    _check_fields(changes, PLACE_FIELDS)
    _check_values(changes)
    if "lat" in changes or "lon" in changes:
        _check_geo(changes.get("lat", place.lat), changes.get("lon", place.lon))
    if "line" in changes:
        _line_for(place.organization, changes)
    before = _snap(place, PLACE_FIELDS)
    _apply(place, PLACE_FIELDS, changes, actor)
    _done(actor, place.organization, "br_map.place.updated", place, before, _snap(place, PLACE_FIELDS), place.name_en)
    return place


@transaction.atomic
def set_jurisdiction(actor: User, line: RailLine, ranges: list[dict[str, Any]]) -> list[Jurisdiction]:
    """Replace a line's km ranges with `ranges` ({km_from, km_to, office: key}); each is a hand-made range (`auto`
    off) that an import keeps. Rules: from < to, inside the line, the office is an SSAE/WAY of this organization, and
    no two ranges overlap (touching at one km is fine). Gaps are allowed: a stretch with no range has no store."""
    org = line.organization
    RailLine.objects.select_for_update().get(pk=line.pk)  # two saves of one line's ranges never interleave
    length = line.segments.order_by("-seq").values_list("km_to", flat=True).first() or Decimal(0)
    offices = {o.key: o for o in Office.objects.filter(organization=org, level__is_store=True)}
    rows: list[tuple[Decimal, Decimal, Office]] = []
    for i, r in enumerate(ranges):
        lo, hi = Decimal(str(r["km_from"])), Decimal(str(r["km_to"]))
        if lo < 0 or hi <= lo:
            raise _invalid(
                f"ranges.{i}",
                "A range needs km from lower than km to.",
                "কিমি থেকে, কিমি পর্যন্তের চেয়ে ছোট হতে হবে।",
                "range",
            )
        if hi > length:
            raise _invalid(
                f"ranges.{i}",
                f"The range ends beyond the line ({length} km).",
                "পরিসর লাইনের বাইরে চলে গেছে।",
                "beyond_line",
            )
        office = offices.get(str(r["office"]))
        if office is None:
            raise _invalid(
                f"ranges.{i}", "The office is not an SSAE/WAY of this organization.", "অফিসটি SSAE/WAY নয়।", "office"
            )
        rows.append((lo, hi, office))
    rows.sort(key=lambda x: x[0])
    for (_, hi, _o), (lo2, _h, _o2) in itertools.pairwise(rows):
        if lo2 < hi:
            raise _invalid("ranges", "Two ranges overlap.", "দুটি পরিসর একটির সঙ্গে আরেকটি মিলে গেছে।", "overlap")
    before = [
        {"km_from": str(j.km_from), "km_to": str(j.km_to), "office": j.office.key}
        for j in line.jurisdictions.select_related("office")
    ]
    line.jurisdictions.all().delete()
    made = [
        Jurisdiction.objects.create(
            organization=org, line=line, km_from=lo, km_to=hi, office=o, auto=False, created_by=actor, updated_by=actor
        )
        for lo, hi, o in rows
    ]
    after = [{"km_from": str(lo), "km_to": str(hi), "office": o.key} for lo, hi, o in rows]
    audit.record(actor, "br_map.jurisdiction.updated", line, {"before": before, "after": after}, organization=org)
    for action, rows_ in (  # one row per range that went or came (D-BR-052)
        ("br_map.jurisdiction.range_removed", [r for r in before if r not in after]),
        ("br_map.jurisdiction.range_added", [r for r in after if r not in before]),
    ):
        for r in rows_:
            audit.record(actor, action, line, {"range": r}, organization=org)
    notify.emit(
        "br.map.edited", actor=actor, ref=("railline", str(line.pk)),
        context={"action": "br_map.jurisdiction.updated", "name": line.code},
    )  # fmt: skip
    return made
