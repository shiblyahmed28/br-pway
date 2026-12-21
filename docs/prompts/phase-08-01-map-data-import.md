# Phase 8.1: Rail map data model and OSM import

> Phase 8 Rail map · Branch `feat/br-8.1-map-data-import` · Next: `phase-08-02-basemap-pmtiles.md`

## Context
Stations, lines, segments, jurisdictions, places and attachments stored as GeoJSON in jsonb (no PostGIS, D-BR-008); import from an OSM export file (HDX 'Bangladesh Railways (OpenStreetMap Export)' or Geofabrik) and the demo file.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_map.md
- docs/DATABASE.md §br_map
- docs/data/stations-demo.json

## Task
1. Models + migration.
2. `import_osm --file railways.geojson [--stations stations.geojson]`: keep `railway=rail` ways with `usage`/`service` main lines, stations `railway=station`; match to existing stations by name/code (bn/en) with a report of unmatched; build RailLine by joining ways along named routes or by manual line definitions file `docs/data/lines-define.json` (station sequences); compute segments between consecutive stations on a line by splitting the merged geometry at the nearest vertices; lengths (haversine) and cumulative km.
3. `import_demo_map` loads `docs/data/stations-demo.json` (straight segments) for environments without OSM data.
4. Jurisdiction seed: for each segment, nearest SSAE/WAY office (demo) — editable later; gangs ranges link (sections).
5. Layer API `/br/map/layers/{lines|segments|stations|offices|places}.geojson` (offices include KPIs only for in-scope offices), detail API, attachments via core files.
6. Tests: segment km continuity; office popup KPIs hidden out of scope; import idempotent.

## Do not touch
- No PostGIS, no GeoDjango.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Demo import creates all lines/segments/stations; layers return valid GeoJSON (validated in test)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/DATABASE.md
- docs/API.md
- docs/modules/br_map.md
- TODO.md: move "8.1" to Done (and "8.2" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 8.1 Rail map data model and OSM import` with footer `Refs: 8.1`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
