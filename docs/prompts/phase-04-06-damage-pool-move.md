# Phase 4.6: Recovered and damage tabs, pool transfer

> Phase 4 Store work · Branch `feat/br-4.6-damage-pool-move` · Next: `phase-04-07-physical-audit.md`

## Context
Complete the returns page: recovered receipt tab (uses 4.4 service), damage/unserviceable write-off with approval (stock moves to blocked until approved), and moving stock between pools in the same office with a challan.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_store.md (rules 8–9)
- docs/mockup/theme.html#returns

## Task
1. Model `PoolTransfer` + damage profile if needed. Services `propose_damage` (blocks qty), approval chain `br.chain.damage`, `on_approved` posts write-off; `pool_move(office, item, grade, from_pool, to_pool, qty, reason)` with In-Charge enforcement `POOL_MOVE`, challan number.
2. UI tabs Recovered and Damage on `ReturnsPage.tsx`; pool move form on the current stock page row action.
3. Tests.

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
- [ ] Damage proposal blocks stock and approval writes it off (test)
- [ ] Pool move appears as out+in in ledger with one challan
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/MANUALS.md
- TODO.md: move "4.6" to Done (and "4.7" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 4.6 Recovered and damage tabs, pool transfer` with footer `Refs: 4.6`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
