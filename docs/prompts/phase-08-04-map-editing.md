# Phase 8.4: Map details editing and attachments

> Phase 8 Rail map · Branch `feat/br-8.4-map-editing` · Next: `phase-09-01-mobile-shell-auth.md`

## Context
Admins add/edit details of tracks, stations and places (and add point places), with photos/attachments; all audited.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html#map (Edit details drawer)
- docs/modules/br_map.md

## Task
1. PATCH APIs with validation; place create (click on map to set point); jurisdiction editor per line (km ranges table with office select; no overlaps validation).
2. Drawer forms per mockup; attachments upload; audit + event `br.map.edited`.
3. Tests: overlap validation; permission.

**UI rule:** Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n files `frontend/src/i18n/{bn,en}/br-*.json` (Bangla wording from the mockup).

## Do not touch
- No geometry drawing of lines in this phase (later).
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Edit station details → popup shows them; audit row created
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- TODO.md: move "8.4" to Done (and "9.1" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 8.4 Map details editing and attachments` with footer `Refs: 8.4`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
