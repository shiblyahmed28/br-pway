# Phase 14.1: Performance at target scale

> Smart Inventory · Phase 14 — Production hardening and pilot · Previous: `phase-13-06-phase13-manual-tests.md` · Next: `phase-14-02-security-review.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 13.6 is built (see `TODO.md` → Done). This step proves the system meets the scale target on one VM and fixes what doesn't.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/STRUCTURE.md (performance targets)
- docs/DECISIONS.md D-022
- docs/REQUIREMENTS.md §9
- docs/CONCEPT.md §92, §99 (business background)

## Task
1. `seed_demo --profile large`: 100k items, 50 warehouses, 2,000 users, 5M+ movements; the only allowed bulk ledger insert, guarded by `ALLOW_TEST_BULK_LEDGER=1` and refusing if any real posting exists; must pass `make ledger-verify`.
2. Locust scenarios in `backend/tests/load/`: enquiry, search, 20-line issue, requisition approve/issue, dashboard, report export.
3. Measure p95 vs targets; profile (pg_stat_statements); fix N+1s, add indexes, tune caches, gunicorn/celery sizing, Postgres config (shared_buffers, work_mem, autovacuum on ledger tables).
4. Decide ledger partitioning with numbers (D-022 outcome). Report in `docs/perf/`.

**Do not touch:** horizontal scaling (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.

## Acceptance criteria
- [ ] All p95 targets met, or a D-entry explaining an accepted deviation
- [ ] ledger-verify passes on the large dataset
- [ ] No functional regressions (`make check`, `make e2e`)
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/DECISIONS.md` (D-022 outcome)
- `docs/DEPLOY.md` (tuning values)
- `TODO.md`: move "14.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(ops): 14.1 performance at target scale` with footer `Refs: 14.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
