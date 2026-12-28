# Phase 1.2: Seed the 49 SSAE/WAY organogram

> Phase 1 Organisation and access · Branch `feat/br-1.2-organogram-seed` · Next: `phase-01-03-office-roles-scope.md`

## Context
Load BR's real structure from `docs/data/organogram-v7.json` (organogram v7 + SSAE/WAY Cumilla): HQ, CE East/West, 10 DEN (1 proposed), 21 AEN/SAEN offices, 49 SSAE/WAY (4 proposed, Kamalapur piloted).

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/data/organogram-v7.json
- docs/DECISIONS.md D-BR-004
- docs/modules/br_org.md

## Task
1. `backend/apps/br_org/seeds.py::seed_organogram` (order 20) reading the JSON: HQ office (`HQ`, Rail Bhaban), zones (`CE-E`, `CE-W`), DENs, sub-division offices (one office each; `aen_code_override` CHT for CGD is a display note only), SSAE/WAY offices with status E/P/L → ACTIVE/PROPOSED/PILOTED and `station_code`.
2. Use `create_office()` from 1.1 so warehouses are created for all 49 SSAE/WAY.
3. Display codes: keep BR codes; where two SSAE/WAY share a display code at the same level (CTG for Chattogram and CGD), give CGD the display code `CGD` (already in the JSON) — the seed must fail loudly on any remaining clash.
4. Add a management command `import_offices --file x.json` (same loader) so the admin can load later edits.
5. Tests: counts per level (1 HQ, 2 zones, 10 DEN, 21 sub-division, 49 SSAE/WAY), 4 proposed, 1 piloted; idempotent.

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
- [ ] `make seed-br` creates exactly 49 SSAE/WAY with warehouses
- [ ] Re-running creates nothing new
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md (offices seeded)
- TODO.md: move "1.2" to Done (and "1.3" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 1.2 Seed the 49 SSAE/WAY organogram` with footer `Refs: 1.2`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
