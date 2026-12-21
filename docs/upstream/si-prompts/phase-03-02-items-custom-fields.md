# Phase 3.2: Items / SKU and custom fields (backend)

> Smart Inventory · Phase 3 — Master data · Previous: `phase-03-01-uom-categories-types.md` · Next: `phase-03-03-suppliers-parties.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 3.1 is built (see `TODO.md` → Done). This step builds the flexible item master with typed custom fields instead of client code.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/masterdata.md
- docs/modules/settings_registry.md (customization)
- docs/DECISIONS.md B14
- docs/CONCEPT.md §21, §22, §27 (business background)

## Task
1. Item model per `docs/DATABASE.md` §3; SKU automatic from a number series (pattern per category/type setting) or manual; `legacy_code` unique per org when set.
2. Base/purchase/issue UOM with conversion validation; tracking BULK/LOT/SERIALIZED; returnable; shelf life.
3. Lock tracking_mode and base_uom once `has_movements` is true: service check **and** a DB trigger (RunSQL).
4. CustomFieldDefinition (entity ITEM/ITEM_TYPE/SUPPLIER/WAREHOUSE/LOT/UNIT, item type specific optional, data type TEXT/NUMBER/DATE/BOOL/CHOICE/MULTI/REF, required, unique, searchable, order) and CustomFieldValue (JSON + `value_text` indexed); validation in services; unique enforced with a lock on the definition.
5. pg_trgm extension + GIN indexes on name_en, name_bn, sku, legacy_code, custom `value_text`; item search selector.
6. API: `/items/` (filters category/type/brand/custom field, `?search=`), `/custom-fields/`.
7. Seeder: about 200 demo items across tracking modes with bn names, including the ones in the mockup (A4 paper, ball pen, toner, laptop, ONU router, copper cable, register book, stapler).

**Do not touch:** stock (5.x); barcodes (7.1); item-warehouse policies (4.2); screens (3.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Client differences are settings/custom fields/templates/profiles — never `if client == …` code.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.
- Quantities `NUMERIC(18,6)`, money `NUMERIC(20,6)`, JSON decimals as strings; never `float`.

## Acceptance criteria
- [ ] Missing required custom field → 400 with field path (test)
- [ ] Changing tracking after has_movements → 422 in service and DB error via raw SQL (tests)
- [ ] Search finds a Bangla name fragment and a legacy code; EXPLAIN shows the trigram index (in report)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 3.2")
- `docs/modules/masterdata.md`
- `TODO.md`: move "3.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(masterdata): 3.2 items / sku and custom fields (backend)` with footer `Refs: 3.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
