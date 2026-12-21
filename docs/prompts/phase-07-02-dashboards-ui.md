# Phase 7.2: The 8 dashboards (UI)

> Phase 7 Dashboards · Branch `feat/br-7.2-dashboards-ui` · Next: `phase-08-01-map-data-import.md`

## Context
Dashboards for HQ, DEN, AEN/SAEN, In-Charge, Store Keeper, Admin with pending tasks and out-of-stock/reorder widgets and the SSAE/WAY picker — exactly like `theme.html#dash` with the demo bar roles.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html#dash (switch roles in the demo bar)
- docs/API.md (7.1)
- docs/upstream (chart library already used by SI)

## Task
1. `features/br-dash/DashboardPage.tsx` choosing layout by dashboard type; components KPI card, ServiceTiles (store roles), TrendCard, PoolDonut, TopUsedBar, SsaeTable with sparkline, ReturnStatusCard, PendingTasksCard, ReorderCard, DeadStockCard, ScopePicker drawer.
2. Use the chart library SI already uses (no new one); style with BR tokens.
3. Monthly-return alert banner for store roles.
4. Each KPI links to its report.

**UI rule:** Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n files `frontend/src/i18n/{bn,en}/br-*.json` (Bangla wording from the mockup).

## Do not touch
- No new chart library.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Screenshots for all 6 role variants matching the mockup
- [ ] Picker narrows numbers
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md (TC-DASH)
- TODO.md: move "7.2" to Done (and "8.1" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 7.2 The 8 dashboards (UI)` with footer `Refs: 7.2`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
