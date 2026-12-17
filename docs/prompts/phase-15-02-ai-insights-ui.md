# Phase 15.2: Screens: AI insights

> Smart Inventory · Phase 15 — AI and intelligence · Previous: `phase-15-01-forecasting-anomalies.md` · Next: `phase-15-03-llm-assistant.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 15.1 is built (see `TODO.md` → Done). This step shows forecasts, suggestions and anomalies to people who decide.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/ai.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §104 (business background)

## Task
1. AI insights page and dashboard widgets: forecast chart per item × warehouse, reorder suggestions with 'Review policy' (opens the normal policy editor), anomalies list with explanation and 'Mark reviewed'.
2. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** .

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- AI reads scope-filtered data and recommends; it never posts, approves, edits or deletes.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.

## Acceptance criteria
- [ ] Applying a suggestion goes through the policy editor and is audited (Playwright)
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/modules/ai.md`: Screens
- `TODO.md`: move "15.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(ai): 15.2 screens: ai insights` with footer `Refs: 15.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
