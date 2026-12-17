# Phase 15.1: Statistical forecasting, reorder suggestions, anomalies (backend)

> Smart Inventory · Phase 15 — AI and intelligence · Previous: `phase-14-05-django-lts-upgrade.md` · Next: `phase-15-02-ai-insights-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 14.5 is built (see `TODO.md` → Done). Useful intelligence without a GPU or an LLM. Module flag `ai`.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/ai.md
- docs/DECISIONS.md D-017
- docs/CONCEPT.md §104 (business background)

## Task
1. Create `backend/apps/ai/`: nightly feature build from the ledger (daily/weekly consumption per item × warehouse).
2. Moving average, simple exponential smoothing, Croston/SBA for intermittent demand; method per series chosen by backtest (MAE/MASE). numpy/pandas/statsmodels only.
3. Suggested reorder point/qty from lead time + service level (shown next to the current policy; applying it is a normal, audited policy edit by a person).
4. ABC (value) / XYZ (variability) classification feeding cycle counts; slow/dead stock; anomaly rules (unusual issue quantity, frequent adjustments by user/location, after-hours postings) with plain bn/en explanations.
5. API `/ai/forecasts/`, `/ai/suggestions/reorder/`, `/ai/anomalies/` (scope-filtered).

**Do not touch:** LLM (15.3); screens (15.2); automatic policy changes (never).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- AI reads scope-filtered data and recommends; it never posts, approves, edits or deletes.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.

## Acceptance criteria
- [ ] Croston beats moving average on a synthetic intermittent series (test)
- [ ] Nothing changes stock or policies without a user action (test)
- [ ] Scope applies to every AI output (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 15.1")
- `docs/modules/ai.md`
- `TODO.md`: move "15.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(ai): 15.1 statistical forecasting, reorder suggestions, anomalies (backend)` with footer `Refs: 15.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
