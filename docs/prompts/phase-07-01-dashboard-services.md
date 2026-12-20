# Phase 7.1: Dashboard KPI services and snapshots

> Phase 7 Dashboards · Branch `feat/br-7.1-dashboard-services` · Next: `phase-07-02-dashboards-ui.md`

## Context
Scope-aware KPI selectors and nightly snapshots feeding the 8 dashboards.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_dash.md

## Task
1. `br_dash/selectors.py` KPIs per module doc; `?offices=` intersect with scope; caching per (user scope hash, offices, day).
2. Nightly snapshot task + backfill command for seeded months.
3. `GET /br/dashboard/{type}/` returning widgets JSON (KPIs with links, trend series, by-pool values, top used, dead stock, SSAE table, return status by DEN, pending tasks, reorder list); type must be allowed for the caller.
4. Tests: numbers equal report totals for the same filters; scope.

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
- [ ] DEN1-CTG dashboard JSON lists only its offices
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/DATABASE.md
- TODO.md: move "7.1" to Done (and "7.2" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 7.1 Dashboard KPI services and snapshots` with footer `Refs: 7.1`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
