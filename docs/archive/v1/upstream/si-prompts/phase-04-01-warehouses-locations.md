# Phase 4.1: Warehouses, location levels, location tree, capacity (backend)

> Smart Inventory · Phase 4 — Warehouses · Previous: `phase-03-06-phase3-manual-tests.md` · Next: `phase-04-02-warehouse-scope-policies.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 3.6 is built (see `TODO.md` → Done). This step models stores the way each client organizes them: warehouses with a configurable location tree, capacity and status.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/warehouses.md
- docs/DATABASE.md §3
- docs/CONCEPT.md §15, §16, §17 (business background)

## Task
1. Create `backend/apps/warehouses/`: Warehouse (type incl. VIRTUAL_TRANSIT/QUARANTINE, status, org unit, address, geo), LocationLevel (per org: default Zone › Aisle › Rack › Shelf › Bin, renameable bn/en, configurable depth), Location (tree, code, full_code, capacity qty/weight/volume + UOM, pickable, receivable, status ACTIVE/INACTIVE/MAINTENANCE/BLOCKED).
2. Auto-create system locations per warehouse: RECEIVING, DISPATCH, IN_TRANSIT (virtual), QUARANTINE.
3. Services: bulk location creation (e.g. Rack R1–R10 × Shelf S1–S5), cycle-safe move, `can_post_to(location, direction)` (INACTIVE/BLOCKED none; MAINTENANCE out only by default), capacity check (soft/hard setting `inventory.capacity_check`).
4. API: `/warehouses/`, `/locations/` (tree per warehouse, bulk).

**Do not touch:** warehouse scope completion and policies (4.2); screens (4.3); putaway (12.1).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Masters are deactivated (`is_active=False`), users are deactivated, the ledger is never deleted.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.

## Acceptance criteria
- [ ] Location code unique within a warehouse; cycle-safe moves (tests)
- [ ] Blocked location rejected by `can_post_to` (test)
- [ ] Bulk create of 50 locations in one call (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 4.1")
- `docs/modules/warehouses.md`
- `TODO.md`: move "4.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(warehouses): 4.1 warehouses, location levels, location tree, capacity (backend)` with footer `Refs: 4.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
