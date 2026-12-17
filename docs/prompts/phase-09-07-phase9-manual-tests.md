# Phase 9.7: Phase 9 manual tests and docs check

> Smart Inventory · Phase 9 — Approvals, requisitions and custody · Previous: `phase-09-06-custody.md` · Next: `/audit-phase 9` then `/phase-done 9` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 9.6 is built (see `TODO.md` → Done). This step verifies approvals, requisitions and custody by hand and adds them to the demo script.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/MANUALS.md
- docs/modules/workflow.md
- docs/CONCEPT.md §52 (business background)

## Task
1. Add `### Approvals`, `### Requisitions`, `### Custody` test cases; add demo-story steps 6–7 (marked v1.4) to the demo script and the Playwright demo spec.
2. Run, log, fix BUG rows (from now on use `fix/NNN-<slug>` branches — D-019).
3. Fix doc drift; regenerate `docs/openapi.yaml`.

**Do not touch:** new features.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.

## Acceptance criteria
- [ ] Every 9.x screen and rule has a test case
- [ ] All PASS or have a fixed BUG row
- [ ] Docs match the code
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/MANUALS.md`
- `TODO.md`: move "9.7" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(docs): 9.7 phase 9 manual tests and docs check` with footer `Refs: 9.7`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
