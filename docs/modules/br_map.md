# Module: Rail map

Backend app: `backend/apps/br_map/` · Frontend: `frontend/src/features/br-map/` · Built in: Phase 8 · Status: see TODO.md

## Purpose
An interactive Bangladesh Railway map in the style of IndiaRailInfo. It shows lines coloured by gauge (double lines dashed), stations (junctions highlighted), and SSAE/WAY, AEN/SAEN, DEN and HQ markers. Clicking a track, station or office shows its details and the responsible offices and users. Admins edit details and attachments. The base map is self-hosted and works offline.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.map.view` | per role (flag on the role) |
| `br.map.edit` | Admin (and roles granted) |

## Entities
Station, RailLine, TrackSegment, Jurisdiction, Place, MapAttachment. Full columns: `docs/DATABASE.md`.

## Workflow
```mermaid
flowchart LR
  O[OSM export GeoJSON, HDX or Geofabrik] --> I[import_osm command: lines, stations, match by name/code] --> DB[(br_map tables)]
  DEMO[docs/data/stations-demo.json] --> I
  DB --> API[/layers/*.geojson/] --> M[MapLibre + PMTiles base map]
```

## Business rules
1. Layers: lines (by gauge, or by jurisdiction when toggled), stations (junction / regular / halt / terminal), offices by level, places (bridges, level crossings).
2. A segment popup shows line, gauge, track, traction, maximum speed, length, km from–to, the stations on the line, and the jurisdiction (SSAE/WAY, AEN/SAEN, DEN, gangs) with users (name, post, phone, profile link).
3. A station popup shows names, code, type, platforms, elevation, position, zone, maintaining office, people, photos and attachments.
4. An office popup shows the KPIs (value, items, below reorder, return status) **only if** the office is in the caller's scope; otherwise only name, level and contacts.
5. Search covers stations and offices (bn/en/code).
6. Jurisdiction is a km range on a line mapped to an SSAE/WAY. The segment's office is the jurisdiction covering the segment midpoint.
7. Labels are shown by zoom level: major junctions first, all stations when zoomed in.
8. OSM data is under ODbL; the attribution "© OpenStreetMap contributors" stays visible.

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Rail map | /br/map | theme.html#map | /br/map/layers/* |
| Edit drawer (track / station / place) | drawer | theme.html#map → Edit details | PATCH /br/map/{kind}/{id}/ |

## Settings (core settings registry)
| Key | Default | Meaning |
|---|---|---|
| `br.map.default_view` | Bangladesh bounds |  |
| `br.map.label_min_zoom` | `{"major":6,"junction":8,"all":10}` |  |

## Events (notification catalogue)
| Event code | Default recipients |
|---|---|
| `br.map.edited` | admin copy |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| Map data import | `MapSource` | demo JSON | OSM GeoJSON (HDX/Geofabrik) |

## Open points
- Office coordinates to be confirmed by BR (Q6).
