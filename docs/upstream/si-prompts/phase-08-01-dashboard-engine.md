# Phase 8.1: Dashboard engine (backend)

> Smart Inventory · Phase 8 — Dashboards, reports and v1.0 release · Previous: `phase-07-05-phase7-manual-tests.md` · Next: `phase-08-02-dashboard-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 7.5 is built (see `TODO.md` → Done). This step builds one dashboard engine that shows each person the right numbers for exactly their scope.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/analytics.md
- docs/modules/rbac.md
- docs/CONCEPT.md §69, §70, §71 (business background)

## Task
1. Create `backend/apps/analytics/`: widget registry (code, bn/en title, permission, params, selector); KPIs and charts listed in `docs/modules/analytics.md`.
2. Operational (`analytics.dashboard.view`) and management (`analytics.dashboard.management_view`) dashboards; filters date range, warehouses (within scope), category.
3. Saved layouts per user + role default layouts; widget data cached per (scope hash, filters) for 60 s.
4. API `/dashboards/`, `/dashboard-widgets/{code}/data/`.

**Do not touch:** screens (8.2); AI widgets (15.2).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.

## Acceptance criteria
- [ ] Sumi's KPIs equal WH-A + WH-B; WH-C excluded (test)
- [ ] Management widget → 403 without permission
- [ ] Cache key changes when scope changes (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 8.1")
- `docs/modules/analytics.md`
- `TODO.md`: move "8.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(analytics): 8.1 dashboard engine (backend)` with footer `Refs: 8.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
