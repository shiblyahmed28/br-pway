# Phase 8.5: Standard report pack

> Smart Inventory · Phase 8 — Dashboards, reports and v1.0 release · Previous: `phase-08-04-report-runner-ui.md` · Next: `phase-08-06-snapshots-search.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 8.4 is built (see `TODO.md` → Done). This step ships the reports clients ask for on day one, all on the 8.3 engine.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/analytics.md (report list)
- docs/CONCEPT.md §73, §102 (business background)

## Task
1. Implement every report in `docs/modules/analytics.md` → Standard report pack, each with sensible default columns, filters, bn/en titles and seeded role access.
2. A fixture-based test per report asserting numbers against a known scenario; EXPLAIN of ledger-based reports shows index use; each < 2 s for 10k rows on seed data.

**Do not touch:** requisition/procurement reports (later phases).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.

## Acceptance criteria
- [ ] Known-scenario numbers match for every report
- [ ] Out-of-scope warehouse never appears (test per report via a shared helper)
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/modules/analytics.md`
- `TODO.md`: move "8.5" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(analytics): 8.5 standard report pack` with footer `Refs: 8.5`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
