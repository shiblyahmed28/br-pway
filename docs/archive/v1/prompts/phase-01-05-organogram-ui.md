# Phase 1.5: Organogram screen and office drawer

> Phase 1 Organisation and access · Branch `feat/br-1.5-organogram-ui` · Next: `phase-01-06-users-roles-ui.md`

## Context
Build the organogram exactly like `theme.html#org`: horizontal level bands, connectors, SSAE/WAY stacked under their AEN, status colours, zoom/pan, zone filter; clicking an office opens a drawer with its info, roles and users; admin can add/edit/move/deactivate offices.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html (route #org; open the drawer for an SSAE/WAY and an AEN)
- docs/mockup/README.md
- docs/modules/br_org.md (Screens)
- docs/API.md (1.3 rows)

## Task
1. `frontend/src/api/brOrg.ts` typed client for the 1.3/1.4 endpoints.
2. `frontend/src/features/br-org/OrganogramPage.tsx`: layout algorithm in `orgLayout.ts` (pure function, unit-tested): columns per sub-division, DEN centred over its columns, CE over its DENs, HQ (DG, ADG) on top, SSAE/WAY stacked under each AEN with an elbow connector; bands with vertical labels using level colours from the API; render with absolutely positioned divs + one SVG for connectors (no new library).
3. Interactions: wheel zoom at cursor, drag to pan, buttons +/−/fit, initial view fits height and centres DG; zone filter (All/East/West); legend (existing/proposed/piloted counts from data).
4. `OfficeDrawer.tsx`: info list, roles cards (name, type chip, scope text, permissions summary, user with avatar/phone), admin actions (New role, Assign user, Edit office, Child office, Deactivate with confirmation). `OfficeForm.tsx` per mockup fields; display-name preview using the template setting.
5. Export: PDF/PNG of the visible chart using the browser print stylesheet (no new library).
6. Add menu entry (group প্রশাসন for Admin; তদারকি for monitoring roles: read-only).
7. Tests: `orgLayout` positions (no overlaps), drawer shows only allowed actions per permission.

**UI rule:** Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n files `frontend/src/i18n/{bn,en}/br-*.json` (Bangla wording from the mockup).

## Do not touch
- No chart/graph library; the mockup approach (divs + SVG) is enough.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Screenshot of full chart, East filter, and an SSAE/WAY drawer in the report
- [ ] Admin adds SSAE/WAY TST under AEN/SAEN Cumilla → appears immediately with roles SSAE-TST, SK-TST
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/modules/br_org.md (Screens)
- docs/MANUALS.md (TC-ORG-0x organogram)
- TODO.md: move "1.5" to Done (and "1.6" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 1.5 Organogram screen and office drawer` with footer `Refs: 1.5`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
