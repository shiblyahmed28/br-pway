# Phase 3.1: BR item attributes, pools, grades, sanction scale, reorder

> Phase 3 Items and opening stock · Branch `feat/br-3.1-br-item-attributes` · Next: `phase-03-02-item-cleanup-import.md`

## Context
Core items get BR attributes through a profile. Pools (Imprest, S A Return, Consumable, Petty, Relief Train) and grades (New, S/H, U/S) are core dimensions from SI-CR-01; BR seeds them and restricts each item to allowed pools.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_items.md
- docs/DATABASE.md §br_items
- docs/DECISIONS.md D-BR-005
- docs/upstream (core pool/grade models from SI-CR-01)

## Task
1. Models `BrItemProfile`, `ItemOfficeSetting`, `ReorderLevel` + migration.
2. Seed pools/grades through core services (codes IMP, SAR, CON, PET, RLF / NEW, SH, US; bn/en names; pool colours from mockup tokens as metadata).
3. Units: ensure core UOMs টা(nos), সেট, ডজন, লিটার, পাউন্ড, গ্যালন, ঘনফুট, ফুট with display format `ft-in` for ফুট (SI-CR-03).
4. Validation hook (core posting pre-check signal or BR service wrapper used by all BR flows): stock may only post into an allowed pool for that item.
5. `services.reorder_level(item, pool, office)` resolution; `sanction_scale(item, office)`; below-reorder detection after each posting (signal from core posting) → `emit('br.stock.below_reorder')` once per crossing (store last state in a small table or cache).
6. API for profile, office settings, reorder levels; attachments via core files (procurement documents, drawings).
7. Tests: allowed-pool enforcement; reorder resolution order; one event per crossing.

## Do not touch
- Do not add pool/grade columns to core tables here; they come from SI-CR-01. If missing, stop and report.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Posting into a disallowed pool fails with a bn/en message (test)
- [ ] Below-reorder event emitted once (test)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/DATABASE.md
- docs/API.md
- docs/modules/br_items.md
- TODO.md: move "3.1" to Done (and "3.2" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 3.1 BR item attributes, pools, grades, sanction scale, reorder` with footer `Refs: 3.1`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
