# Phase 8.6: Monthly snapshots, monthly email, global search

> Smart Inventory · Phase 8 — Dashboards, reports and v1.0 release · Previous: `phase-08-05-standard-reports.md` · Next: `phase-08-07-v1-demo-release.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 8.5 is built (see `TODO.md` → Done). This step closes every month with a frozen picture of stock and an automatic email, and adds the header search.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/analytics.md
- docs/DECISIONS.md B17
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §78, §79, §91 (business background)

## Task
1. Snapshot service from the ledger for a period; immutable lines (trigger); re-run refused for an existing period; backfill command.
2. Beat at 00:30 Asia/Dhaka on day 1 (setting) → snapshot → monthly stock statement (per warehouse + consolidated) as PDF + XLSX emailed to rule recipients, **each recipient gets only their scope** (cache by scope hash); event `inventory.monthly_snapshot_ready`.
3. Global search API `/search/` (items by SKU/names/legacy code, units by OID/serial, lots, documents by number, locations by code; scope-filtered; top 5 per type) and the header search UI with keyboard navigation.
4. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** advanced search page and saved searches (13.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.

## Acceptance criteria
- [ ] Closing of month N = opening of month N+1 (test)
- [ ] Snapshot equals ledger-derived figures; UPDATE on snapshot lines fails (tests)
- [ ] Recipient with scope WH-A gets only WH-A figures (test)
- [ ] Search never returns out-of-scope documents (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 8.6")
- `docs/modules/analytics.md`
- `TODO.md`: move "8.6" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(analytics): 8.6 monthly snapshots, monthly email, global search` with footer `Refs: 8.6`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
