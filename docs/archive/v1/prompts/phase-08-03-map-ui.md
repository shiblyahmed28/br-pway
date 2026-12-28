# Phase 8.3: Rail map screen (layers, search, popups, people)

> Phase 8 Rail map · Branch `feat/br-8.3-map-ui` · Next: `phase-08-04-map-editing.md` · ★ use your strongest model and review carefully

## Context
The IndiaRailInfo-style interactive map from `theme.html#map`: lines by gauge (double dashed), jurisdiction colouring, stations with zoom-based labels, office markers by level, search, popups for track/station/office with responsible users.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html#map (click a track, a station, an office; toggle layers)
- docs/modules/br_map.md (rules)
- docs/API.md (8.1)

## Task
1. `features/br-map/RailMapPage.tsx` using `MapView`: GeoJSON sources from layer API; line layers (casing + colour by gauge via data expression; double-track dash overlay; selected highlight), jurisdiction mode (colour by office), station circles (junction ring) with symbol labels by zoom (settings `br.map.label_min_zoom`), office markers (SVG pins/diamonds/squares like mockup as icons), places.
2. Panels: layers (checkboxes), search (stations/offices bn/en/code → fly to + open popup), zoom, legend, info panel (right) with the popup contents from the module doc, person rows linking to user profile and `tel:` links.
3. Permission: page visible only with `br.map.view`; edit buttons only with `br.map.edit`.
4. Attribution control: '© OpenStreetMap contributors' + Protomaps.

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
- [ ] Screenshots: overview, zoomed with labels, track popup, office popup (in scope vs out of scope)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md (TC-MAP)
- TODO.md: move "8.3" to Done (and "8.4" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 8.3 Rail map screen (layers, search, popups, people)` with footer `Refs: 8.3`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
