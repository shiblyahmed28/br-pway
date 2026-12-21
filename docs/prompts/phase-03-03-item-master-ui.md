# Phase 3.3: Item master screen

> Phase 3 Items and opening stock · Branch `feat/br-3.3-item-master-ui` · Next: `phase-03-04-opening-stock.md`

## Context
Admin/HQ maintain items: list with KPIs, filters (pool, gauge), item drawer with BR attributes, allowed pools, sanction scale (default + office overrides), reorder per pool, specification and procurement attachments, duplicate warning — like `theme.html#items`.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html#items
- docs/modules/br_items.md
- docs/API.md (3.1 rows)

## Task
1. `features/br-items/ItemMasterPage.tsx` (KPI cards, filters, table with pool chips coloured by pool token, docs count).
2. `ItemDrawer.tsx` with all fields in the mockup; similar-name warning using the normaliser API `GET /br/items/similar/?name=`; office overrides table (sanction scale, enabled) and reorder grid (pool × default/office).
3. Excel import of items (core import if present, else BR import endpoint with row errors).
4. Menu entry (প্রশাসন → আইটেম মাস্টার).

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
- [ ] Creating an item whose normalised name exists shows the merge warning
- [ ] Screenshot in report
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md (TC-ITEMS)
- TODO.md: move "3.3" to Done (and "3.4" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 3.3 Item master screen` with footer `Refs: 3.3`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
