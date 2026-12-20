# Phase 1.1: Office levels and office tree (synced with core)

> Phase 1 Organisation and access · Branch `feat/br-1.1-office-model` · Next: `phase-01-02-organogram-seed.md` · ★ use your strongest model and review carefully

## Context
BR's hierarchy is HQ → Zone (CE) → Division (DEN) → Sub-division (AEN/SAEN) → SSAE/WAY. Offices must mirror core org units (and warehouses for SSAE/WAY) so core scope works unchanged (D-BR-003).

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_org.md
- docs/DATABASE.md §br_org
- docs/DECISIONS.md D-BR-003, D-BR-004
- docs/upstream/SI-DATABASE.md (org units, warehouses)

## Task
1. Models in `backend/apps/br_org/models.py`: `OfficeLevel`, `Office` exactly as in DATABASE.md (with `org_unit` one-to-one to the core org unit model and `warehouse` one-to-one null to the core warehouse model). Migration.
2. `services.py`: `create_office(level, parent, display_code, name_bn, name_en, status, station_code=None, lat=None, lon=None, actor)` → creates core org unit under the parent's org unit (through core services, not ORM writes), creates a core warehouse when `level.is_store`, builds `key` (prefix rules from D-BR-004: HQ, CE-E/CE-W, DEN{n}-{code}, SAEN-{code} for sub-division office key `SUBDIV-{code}`, SSAE/WAY-{code}), validates uniqueness, audits.
3. `update_office`, `move_office(new_parent)` (re-parent org unit too; reject cycles), `deactivate_office` (refuse if any stock balance ≠ 0 or open documents; check via core selectors).
4. `selectors.py`: `office_tree()` (single query + build tree), `descendants(office)`, `office_by_key()`.
5. Seed step `seeds.py::seed_levels` (5 levels with colours from the mockup).
6. Tests: create each level; key format; warehouse only for store level; move recomputes nothing yet (scope comes in 1.3) but keeps org-unit tree identical to office tree (property test over random moves); deactivate refused with stock.

## Do not touch
- Do not create org units or warehouses with direct ORM calls on core models; call core services.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Office tree and core org-unit tree are always identical (test)
- [ ] `deactivate_office` refuses when stock exists (test)
- [ ] DATABASE.md matches the migration
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/DATABASE.md
- docs/modules/br_org.md
- TODO.md: move "1.1" to Done (and "1.2" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 1.1 Office levels and office tree (synced with core)` with footer `Refs: 1.1`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
