# Phase 8.8: Phase 8 manual tests and docs check

> Smart Inventory · Phase 8 — Dashboards, reports and v1.0 release · Previous: `phase-08-07-v1-demo-release.md` · Next: `/audit-phase 8` then `/phase-done 8` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 8.7 is built (see `TODO.md` → Done). This step verifies dashboards and reports and does a full demo rehearsal before tagging v1.0.0.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/MANUALS.md
- docs/modules/analytics.md
- docs/CONCEPT.md §72 (business background)

## Task
1. Add `### Dashboards`, `### Reports`, `### Snapshots and search` test cases; run TC-SCOPE-04.
2. Run the whole demo script once on the demo (or prod-like) stack; log results.
3. Fix BUG rows; fix doc drift; regenerate `docs/openapi.yaml`.

**Do not touch:** new features.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.

## Acceptance criteria
- [ ] Every 8.x screen and rule has a test case
- [ ] Full demo script PASS
- [ ] Docs match the code
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/MANUALS.md`
- `TODO.md`: move "8.8" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(docs): 8.8 phase 8 manual tests and docs check` with footer `Refs: 8.8`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
