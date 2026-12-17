# Phase 8.2: Screens: dashboards

> Smart Inventory · Phase 8 — Dashboards, reports and v1.0 release · Previous: `phase-08-01-dashboard-engine.md` · Next: `phase-08-03-report-engine.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 8.1 is built (see `TODO.md` → Done). This step builds the dashboard screens.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/analytics.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §69, §70 (business background)

## Task
1. Dashboard like `theme.html#dashboard`: scope note, KPI cards, receipts-vs-issues chart, stock by warehouse, low stock, recent activity; drag/resize edit mode; save layout.
2. Charts: choose one library bundled locally (e.g. ECharts via echarts-for-react) and record it in DECISIONS; series colours from `--chart-1…5`, same meaning in every chart, readable in all four themes.
3. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** custom widget builder (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.

## Acceptance criteria
- [ ] Layout persists per user (Playwright)
- [ ] Charts readable in Dark theme (screenshot in report)
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/modules/analytics.md`: Screens
- `docs/DECISIONS.md`: chart library
- `TODO.md`: move "8.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(analytics): 8.2 screens: dashboards` with footer `Refs: 8.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
