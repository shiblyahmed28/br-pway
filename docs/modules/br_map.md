# Module: Rail map

Backend app: `backend/apps/br_map/` · Frontend: `frontend/src/features/br-map/` · Built in: Phase 8 · Status: see TODO.md

## Purpose
An interactive Bangladesh Railway map in the style of IndiaRailInfo. It shows lines coloured by gauge (double lines dashed), stations (junctions highlighted), and SSAE/WAY, AEN/SAEN, DEN and HQ markers. Clicking a track, station or office shows its details and the responsible offices and users. Admins edit details and attachments. The base map is self-hosted and works offline.

## Users and permissions
| Permission / role | Can |
|---|---|
| `br.map.view` | per role (flag on the role). Out of scope an office popup shows name, post and the office's phone and e-mail only; personal mobile and e-mail only in scope or with `br.hrm.manage`; user id only with `br.hrm.manage` (D-BR-048 (19)). Stations and places carry an `active` flag: editors hide them (`?hidden=1` shows them); a station in use cannot be hidden (D-BR-048 (20)). |
| `br.map.edit` | Admin (and roles granted) |

## Entities
Station, RailLine, TrackSegment, Jurisdiction, Place. Photos and papers are core attachments (owner types `br_map.*`, D-BR-046). Full columns: `docs/DATABASE.md`.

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

## Import (8.1)
| Command | What |
|---|---|
| `python manage.py import_demo_map` | the 86 stations and 29 lines of `docs/data/stations-demo.json` with straight segments (also the seed step `demo_map`) |
| `seed_br_demo --only demo_map` | the same, and the km ranges of Cumilla and Laksam on the main line as set by hand (invented for the demo, D-BR-099); the automatic ranges fill the rest |
| `python manage.py import_osm --file railways.geojson [--stations stations.geojson] [--lines lines-define.json]` | keeps `railway=rail` ways except yards, sidings, spurs and industrial/military/tourism use; matches `railway=station` points to our stations by code (`ref`) or Bangla/English name (matched stations take the OSM position and id); builds each line of `docs/data/lines-define.json` with the shortest path over the ways between consecutive stations (a station more than 2 km from any way is drawn straight and counted); prints the unmatched OSM stations and unknown codes |
| `python manage.py import_osm_places --file places.json` | level crossings and rail bridges within 100 m of the mapped lines, one per spot, marked `OSM`; places a person entered, edited or hid are left alone (D-BR-083) |

The file of `import_osm_places` is the answer of this Overpass query (https://overpass-api.de, ODbL): `[out:json][timeout:90]; area["ISO3166-1"="BD"][admin_level=2]->.bd; ( node["railway"="level_crossing"](area.bd); way["railway"="rail"]["bridge"](area.bd); ); out geom;`

Both are idempotent (rows are updated by code; segments by line and order, so attachments stay attached). After each, every segment's midpoint goes to the nearest store (positions: the office's lat/lon, else its station) and neighbouring segments of one store merge into a km range (`auto`); ranges edited by hand are kept. The app keeps a copy of the two data files in `apps/br_map/data/` (a test keeps them equal to `docs/data/`).

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| Rail map (8.3) | /br/map (`br.map.view`) | theme.html#map | /br/map/layers/*, /br/map/config/, /br/map/{kind}/{id}/ |
| Edit drawer (track / station / place) | drawer | theme.html#map → Edit details | PATCH /br/map/{kind}/{id}/ |

## The map screen (8.3)
`features/br-map/RailMapPage.tsx` on `MapView`: tracks as MapLibre line layers (white casing, colour by gauge, dashed white overlay for double track, wide grey line under the selected track, a wide invisible layer for clicks), jurisdiction mode (colour per store), station circles (red ring for junction/terminal) and places as circle layers. Offices are DOM markers (star HQ, square zone/division, diamond sub-division, pin SSAE/WAY) and station names are DOM labels shown by zoom from `br.map.label_min_zoom`, so no glyph files are needed (D-BR-047). Search finds stations and offices by Bangla/English name or code, flies there and opens the panel. The info panel shows the popup contents above; people have `tel:` links and, with `br.hrm.manage`, a profile link. The edit button appears only with `br.map.edit` and opens the editor (8.4).

## Editing (8.4)
With `br.map.edit` the info panel has **Edit** (station, track, place) and the page has **Add place** (click a point on the map). The drawer (`EditDrawer.tsx`) edits station details, a track's overrides and its line's names and traction, a place, and a line's **jurisdiction ranges** (table of km from / km to / SSAE/WAY, add and remove rows; saving replaces the line's ranges; overlaps and ranges beyond the line are refused by the server). Photos and papers use the shared attachment list on the panel (owner types `br_map.*`). Every save is audited and raises `br.map.edited` (admin copy). Line geometry is not edited here (a later step).

Attachments (CR-108): the map owner types are `public_to_viewers` (every holder of `br.map.view` and `files.attachment.view` reads the list, whatever the office scope) and adding a file needs `br.map.edit` as well as `files.attachment.upload`.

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
- The real OSM file (HDX or Geofabrik) has not been imported; the demo positions are approximate. Line definitions (`lines-define.json`) are the demo's station sequences and need BR's review.


## Zone colours and the shape of the country (D-BR-111, D-BR-144)
The offices layer (`/map/layers/offices.geojson`) carries `zone` on every office: the key of the zone above it (`CE-E`, `CE-W`), empty for HQ. An SSAE/WAY pin is amber in the East zone and blue in the West zone, as in the charts (`docs/KPI.md`); other levels keep their colour; the legend lists both and stands under the layer list in one column. Bangladesh is drawn white with a blue outline from `frontend/public/br/bangladesh-border.geojson` (Natural Earth, public domain), under the water layer. Tests: `test_every_office_says_which_zone_it_belongs_to`, `mapLogic.test.ts` (zone colours), `MapView.test.tsx` (layer order, same-origin).
