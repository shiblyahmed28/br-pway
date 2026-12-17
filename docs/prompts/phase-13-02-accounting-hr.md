# Phase 13.2: Accounting journal export and employee sync

> Smart Inventory · Phase 13 — Integration and customization · Previous: `phase-13-01-external-api-webhooks.md` · Next: `phase-13-03-print-templates.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 13.1 is built (see `TODO.md` → Done). This step gives finance a clean journal file from inventory values and keeps employees in sync — without building accounting or HR.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/integration.md
- docs/DECISIONS.md D-007, D-020
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §90 (business background)

## Task
1. GlAccountMapping (inventory, consumption by org unit/cost centre, GRNI, adjustment/loss) with precedence; AccountingExportBatch for a period summarising movements' value deltas.
2. `AccountingExportAdapter`: generic CSV (mock/default), Tally Prime XML, iBAS++ CSV (layout TBD — REQUIREMENTS Q3; build behind a flag); re-export prevention and batch history; optional period lock (blocks backdated postings).
3. Employee sync via CSV/XLSX import or `/ext/v1/employees/` upsert; deactivate missing (option); link to users.
4. Screens: GL mapping, export batches, employee sync.
5. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.
6. Build an adapter interface plus a `MockAdapter`; a setting chooses the implementation. The real adapter comes later.

**Do not touch:** general ledger, payables, payroll (out of product scope).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Quantities `NUMERIC(18,6)`, money `NUMERIC(20,6)`, JSON decimals as strings; never `float`.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.

## Acceptance criteria
- [ ] Every batch balances (debits = credits) (test)
- [ ] Same period not exported twice without explicit re-export (test)
- [ ] Locked period blocks backdated posting (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 13.2")
- `docs/modules/integration.md`
- `TODO.md`: move "13.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(integration): 13.2 accounting journal export and employee sync` with footer `Refs: 13.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
