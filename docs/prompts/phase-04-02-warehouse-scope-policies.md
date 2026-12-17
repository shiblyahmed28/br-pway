# Phase 4.2: Warehouse scope completion, team, item-warehouse policies

> Smart Inventory · Phase 4 — Warehouses · Previous: `phase-04-01-warehouses-locations.md` · Next: `phase-04-03-warehouses-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 4.1 is built (see `TODO.md` → Done). This step finishes the warehouse part of the authorization engine and adds item-warehouse policies.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/rbac.md (reference scenario)
- docs/modules/warehouses.md
- docs/DECISIONS.md D-008
- docs/CONCEPT.md §13, §14, §15 (business background)

## Task
1. Add warehouse FKs: `RoleWarehouseScope`, `RoleAssignmentWarehouse` (migrations in `core/rbac`); `effective_scope` now returns warehouse ids (ORG_UNIT → warehouses in the unit's subtree, including ones added later).
2. Warehouse team selector (assignments grouped by role) and `/warehouses/{id}/team/`. No in-charge fields.
3. ItemWarehousePolicy (allowed, min, max, reorder point/qty, lead time, default location, ABC class) and ItemTypeWarehouseRule; `is_item_allowed(item, warehouse)`.
4. Import adapters for warehouses and locations (full code) in `apps/imports`.
5. Seeder: WH-A Central Store, WH-B Chattogram Depot, WH-C Sylhet Site with location trees; demo assignments from `docs/MANUALS.md` (Abul/Moinal @A, Hossain/Kamrul @B, Sumi @A+B, Nazrul @Head Office unit).
6. Automated reference scenario test (`docs/modules/rbac.md`) — the warehouse-visibility parts now.

**Do not touch:** screens (4.3); stock parts of the scenario (6.7, 8.5).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.

## Acceptance criteria
- [ ] Abul lists warehouses → only WH-A; GET WH-B → 404
- [ ] Sumi sees WH-A and WH-B, never WH-C
- [ ] A warehouse added later to an org unit appears in that unit's ORG_UNIT scope (test)
- [ ] Authorization matrix and isolation harness cover the new URLs
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 4.2")
- `docs/modules/rbac.md`, `docs/modules/warehouses.md`
- `TODO.md`: move "4.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(warehouses): 4.2 warehouse scope completion, team, item-warehouse policies` with footer `Refs: 4.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
