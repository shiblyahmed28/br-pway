# Phase 3.1: UOM, conversions, categories, item types, brands, manufacturers

> Smart Inventory · Phase 3 — Master data · Previous: `phase-02-05-phase2-manual-tests.md` · Next: `phase-03-02-items-custom-fields.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 2.5 is built (see `TODO.md` → Done). This step builds the building blocks of the item master so admins define units, categories and types before items.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/masterdata.md
- docs/DATABASE.md §3
- docs/CONCEPT.md §18, §19, §20, §23, §25, §26 (business background)

## Task
1. Create `backend/apps/masterdata/` (models, services.py, selectors.py, api/, permissions.py, settings_defs.py, tests/).
2. Models: UOM (class COUNT/WEIGHT/LENGTH/VOLUME/AREA/TIME/OTHER, symbol, decimals_allowed), UOMConversion (generic or item-specific — item FK nullable, added in 3.2), Category (tree, materialized path, max depth setting), ItemType (default tracking, default UOM, returnable default), Brand, Manufacturer. Soft delete.
3. `services.convert(qty, from_uom, to_uom, item=None)` with Decimal, ROUND_HALF_UP at 6 dp; cross-class only through an item-specific rule.
4. API for all of them with permissions `masterdata.uom.manage`, `masterdata.category.manage` (and view permissions).
5. Seeder: units PCS, BOX, KG, G, L, ML, M, CM, SET, PAIR, REAM, DOZEN, ROLL (bn/en), BOX(12)=PCS conversion, demo categories (Stationery › Paper, ICT Equipment, Electrical), item types (Consumable, Asset, Spare part).

**Do not touch:** items (3.2); screens (3.4); identification policies (7.3).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Quantities `NUMERIC(18,6)`, money `NUMERIC(20,6)`, JSON decimals as strings; never `float`.
- Masters are deactivated (`is_active=False`), users are deactivated, the ledger is never deleted.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.

## Acceptance criteria
- [ ] BOX(12)→PCS and back exact; KG→G; cross-class without an item rule → 400 (tests)
- [ ] Category moved under its own descendant → 400
- [ ] Deactivated category rejected for new item types/items (server-side test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 3.1")
- `docs/modules/masterdata.md`
- `TODO.md`: move "3.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(masterdata): 3.1 uom, conversions, categories, item types, brands, manufacturers` with footer `Refs: 3.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
