"""br_map: the rail network as plain tables with GeoJSON in jsonb (no PostGIS, D-BR-008). Docs: docs/DATABASE.md."""

from __future__ import annotations

from django.db import models
from django.db.models import Q

from core.common.models import BaseModel, OrgOwnedModel


class Gauge(models.TextChoices):
    BROAD = "BG", "Broad gauge"
    METRE = "MG", "Metre gauge"
    DUAL = "DG", "Dual gauge"


class Track(models.TextChoices):
    SINGLE = "S", "Single line"
    DOUBLE = "D", "Double line"


class StationType(models.TextChoices):
    JUNCTION = "JUNCTION", "Junction"
    REGULAR = "REGULAR", "Regular"
    HALT = "HALT", "Halt"
    TERMINAL = "TERMINAL", "Terminal / border"


class Source(models.TextChoices):
    DEMO = "DEMO", "Demo file"
    OSM = "OSM", "OpenStreetMap"
    MANUAL = "MANUAL", "Entered by hand"


class Station(BaseModel, OrgOwnedModel):
    code = models.CharField(max_length=20)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    type = models.CharField(max_length=10, choices=StationType.choices, default=StationType.REGULAR)
    lat = models.DecimalField(max_digits=9, decimal_places=6)
    lon = models.DecimalField(max_digits=9, decimal_places=6)
    platforms = models.PositiveSmallIntegerField(null=True, blank=True)
    elevation_m = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    address = models.TextField(blank=True, default="")
    zone = models.CharField(max_length=60, blank=True, default="")
    details_bn = models.TextField(blank=True, default="")
    details_en = models.TextField(blank=True, default="")
    osm_id = models.CharField(max_length=40, blank=True, default="")
    active = models.BooleanField(default=True)  # a wrongly entered station is hidden, not deleted (D-BR-048 (20))
    source = models.CharField(max_length=8, choices=Source.choices, default=Source.MANUAL)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "code"], name="uniq_br_station_code"),
            models.CheckConstraint(condition=Q(lat__gte=-90, lat__lte=90), name="br_station_lat_range"),
            models.CheckConstraint(condition=Q(lon__gte=-180, lon__lte=180), name="br_station_lon_range"),
        ]

    def __str__(self) -> str:
        return self.code


class RailLine(BaseModel, OrgOwnedModel):
    code = models.CharField(max_length=20)
    name_bn = models.CharField(max_length=200)
    name_en = models.CharField(max_length=200)
    gauge = models.CharField(max_length=2, choices=Gauge.choices)
    track = models.CharField(max_length=1, choices=Track.choices, default=Track.SINGLE)
    traction = models.CharField(max_length=30, blank=True, default="")
    mps_kmh = models.PositiveSmallIntegerField(null=True, blank=True)  # maximum permissible speed
    geometry = models.JSONField(default=dict)  # GeoJSON LineString, the segments joined
    km_start = models.DecimalField(max_digits=8, decimal_places=3, default=0)
    station_codes = models.JSONField(default=list)  # the stations in order along the line
    details_bn = models.TextField(blank=True, default="")
    details_en = models.TextField(blank=True, default="")
    osm_ids = models.JSONField(default=list)
    source = models.CharField(max_length=8, choices=Source.choices, default=Source.MANUAL)

    class Meta:
        ordering = ["code"]
        constraints = [models.UniqueConstraint(fields=["organization", "code"], name="uniq_br_line_code")]

    def __str__(self) -> str:
        return self.code


class TrackSegment(BaseModel, OrgOwnedModel):
    """The stretch between two consecutive stations of a line. `km_from`/`km_to` run on from the line's start."""

    line = models.ForeignKey(RailLine, on_delete=models.CASCADE, related_name="segments")
    seq = models.PositiveSmallIntegerField()
    from_station = models.ForeignKey(Station, on_delete=models.PROTECT, related_name="+")
    to_station = models.ForeignKey(Station, on_delete=models.PROTECT, related_name="+")
    geometry = models.JSONField(default=dict)  # GeoJSON LineString
    km_from = models.DecimalField(max_digits=8, decimal_places=3)
    km_to = models.DecimalField(max_digits=8, decimal_places=3)
    length_km = models.DecimalField(max_digits=8, decimal_places=3)
    gauge = models.CharField(max_length=2, choices=Gauge.choices, blank=True, default="")  # overrides of the line
    track = models.CharField(max_length=1, choices=Track.choices, blank=True, default="")
    mps_kmh = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["line__code", "seq"]
        constraints = [
            models.UniqueConstraint(fields=["line", "seq"], name="uniq_br_segment_seq"),
            models.CheckConstraint(condition=Q(km_from__lte=models.F("km_to")), name="br_segment_km_order"),
        ]


class Jurisdiction(BaseModel, OrgOwnedModel):
    """A km range of a line looked after by one SSAE/WAY. `auto` rows come from the nearest-office rule and are
    rebuilt by an import; a row edited by hand is `auto=False` and kept."""

    line = models.ForeignKey(RailLine, on_delete=models.CASCADE, related_name="jurisdictions")
    km_from = models.DecimalField(max_digits=8, decimal_places=3)
    km_to = models.DecimalField(max_digits=8, decimal_places=3)
    office = models.ForeignKey(
        "br_org.Office", on_delete=models.CASCADE, related_name="+"
    )  # a reset takes them with it
    auto = models.BooleanField(default=True)

    class Meta:
        ordering = ["line__code", "km_from"]
        constraints = [models.CheckConstraint(condition=Q(km_from__lte=models.F("km_to")), name="br_juris_km_order")]


class PlaceKind(models.TextChoices):
    BRIDGE = "BRIDGE", "Bridge"
    LEVEL_CROSSING = "LEVEL_CROSSING", "Level crossing"
    OFFICE = "OFFICE", "Office"
    WORKSHOP = "WORKSHOP", "Workshop"
    OTHER = "OTHER", "Other"


class Place(BaseModel, OrgOwnedModel):
    kind = models.CharField(max_length=16, choices=PlaceKind.choices, default=PlaceKind.OTHER)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    lat = models.DecimalField(max_digits=9, decimal_places=6)
    lon = models.DecimalField(max_digits=9, decimal_places=6)
    line = models.ForeignKey(RailLine, null=True, blank=True, on_delete=models.SET_NULL, related_name="places")
    km = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    details_bn = models.TextField(blank=True, default="")
    details_en = models.TextField(blank=True, default="")
    active = models.BooleanField(default=True)  # hidden, not deleted (D-BR-048 (20))
    osm_id = models.CharField(max_length=40, blank=True, default="")
    source = models.CharField(max_length=8, choices=Source.choices, default=Source.MANUAL)  # an edit makes it MANUAL

    class Meta:
        ordering = ["kind", "name_en"]
        constraints = [
            models.CheckConstraint(condition=Q(lat__gte=-90, lat__lte=90), name="br_place_lat_range"),
            models.CheckConstraint(condition=Q(lon__gte=-180, lon__lte=180), name="br_place_lon_range"),
            models.UniqueConstraint(
                fields=["organization", "osm_id"], condition=~Q(osm_id=""), name="uniq_br_place_osm"
            ),
        ]
