# Phase 8.2: Self-hosted base map (PMTiles + MapLibre)

> Phase 8 Rail map · Branch `feat/br-8.2-basemap-pmtiles` · Next: `phase-08-03-map-ui.md`

## Context
Offline base map for Bangladesh served by Nginx, rendered by MapLibre (D-BR-009).

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/DECISIONS.md D-BR-009
- docs/DEPLOY.md (Base map file)

## Task
1. `deploy/br/maps/fetch.sh`: download the `pmtiles` CLI binary for the host OS into `deploy/br/maps/bin/`, run `pmtiles extract <latest Protomaps daily build URL> bangladesh.pmtiles --bbox=88.0,20.5,92.8,26.7 --maxzoom=14`; print size; document the URL source (Protomaps builds page) and that the human must run it with internet.
2. Nginx: `deploy/br/nginx/maps.conf` serving `/maps/` from `MAPS_DIR` with `Accept-Ranges`, CORS same-origin, caching headers; include it in dev and prod nginx configs via the include hook SI provides (if none, UPSTREAM CR).
3. Frontend deps `maplibre-gl`, `pmtiles`, Protomaps basemap style package or a hand-written style JSON in `features/br-map/style/` using BR tokens (land #F6F3EA, water #CFE3EC, neighbours #E7EBE3); glyphs/sprites bundled under `frontend/public/br/map/` (download script documented).
4. `MapView.tsx` base component registering the pmtiles protocol; shows Bangladesh bounds; fallback message when the file is missing.
5. D-BR entries for the dependencies.

**UI rule:** Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n files `frontend/src/i18n/{bn,en}/br-*.json` (Bangla wording from the mockup).

## Do not touch
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] With the file present, base map renders offline (network tab: only same-origin requests)
- [ ] Without the file, a friendly message and the layers still show on a plain background
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/DEPLOY.md
- docs/DECISIONS.md
- TODO.md: move "8.2" to Done (and "8.3" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 8.2 Self-hosted base map (PMTiles + MapLibre)` with footer `Refs: 8.2`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
