# Phase 4.3: Screens: warehouses, location tree, team, policies

> Smart Inventory · Phase 4 — Warehouses · Previous: `phase-04-02-warehouse-scope-policies.md` · Next: `phase-04-04-phase4-manual-tests.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 4.2 is built (see `TODO.md` → Done). This step builds the warehouse screens and adds warehouse chips to role assignments.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/warehouses.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §16, §17 (business background)

## Task
1. `features/warehouses/`: list; detail with tabs Locations (tree with drag-move, status badges, capacity meter — like `theme.html#warehouse`), Team (from assignments, read-only with a link to Users), Policies (item-warehouse table, inline edit).
2. Bulk location dialog; location levels settings page.
3. `components/WarehousePicker` (scope-filtered) and `LocationTreeSelect`; role assignment editor now supports warehouse lists.
4. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** stock tabs (6.4); putaway rules (12.1).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.

## Acceptance criteria
- [ ] Create warehouse + 50 locations via bulk dialog (Playwright)
- [ ] Team tab shows exactly the assignments in scope
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/modules/warehouses.md`: Screens
- `TODO.md`: move "4.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(warehouses): 4.3 screens: warehouses, location tree, team, policies` with footer `Refs: 4.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
