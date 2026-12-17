# Phase 8.3: Report engine: formats, column selection, access, background runs

> Smart Inventory · Phase 8 — Dashboards, reports and v1.0 release · Previous: `phase-08-02-dashboard-ui.md` · Next: `phase-08-04-report-runner-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 8.2 is built (see `TODO.md` → Done). This step builds one report engine so every report gets the same filters, scope, columns, formats and access control.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/analytics.md
- docs/DECISIONS.md D-013
- docs/CONCEPT.md §72, §74, §75, §76, §77 (business background)

## Task
1. ReportDefinition registry (code, bn/en title, scope-aware selector, column catalogue with type/format/default-visible, filters, supports_combined), ReportRoleAccess (VIEW/EXPORT_PDF/EXPORT_XLSX/EXPORT_CSV) + admin API.
2. Renderers: JSON (paginated), XLSX (openpyxl write-only, styled header, Bangla), CSV (UTF-8 BOM), PDF (WeasyPrint, organization branding header, filters summary, page numbers, bn/en). The selected columns drive all four.
3. Combined (one table + totals across scoped warehouses) and separate (section per warehouse) modes.
4. Threshold (> 5,000 rows or PDF > 20 pages, setting) → Celery job with ReportExecution, notification when ready, signed download; SavedReport per user. Every export audited.
5. One sample report (stock balance) to prove the engine.

**Do not touch:** the full report pack (8.5); subscriptions (13.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.

## Acceptance criteria
- [ ] Hidden columns absent from all four formats (tests open the files)
- [ ] Role without EXPORT_XLSX → 403 on XLSX
- [ ] Combined totals only over scoped warehouses
- [ ] Bangla text extractable from PDF and present in XLSX
- [ ] Large report runs async and notifies
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 8.3")
- `docs/modules/analytics.md`
- `TODO.md`: move "8.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(analytics): 8.3 report engine: formats, column selection, access, background runs` with footer `Refs: 8.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
