# Phase 6.8: Phase 6 manual tests and docs check

> Smart Inventory · Phase 6 — Stock documents and transfers · Previous: `phase-06-07-reorder-expiry-alerts.md` · Next: `/audit-phase 6` then `/phase-done 6` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 6.7 is built (see `TODO.md` → Done). This step verifies all stock documents and transfers by hand.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/MANUALS.md
- docs/modules/inventory.md
- docs/CONCEPT.md §44, §46 (business background)

## Task
1. Add `### Stock documents`, `### Transfers`, `### Reorder` test cases; run TC-SCOPE-03.
2. Run, log, fix BUG rows with failing tests first.
3. Fix doc drift; regenerate `docs/openapi.yaml`.

**Do not touch:** new features.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.

## Acceptance criteria
- [ ] Every 6.x screen and rule has a test case
- [ ] TC-SCOPE-03 PASS
- [ ] Docs match the code
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/MANUALS.md`
- `TODO.md`: move "6.8" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(docs): 6.8 phase 6 manual tests and docs check` with footer `Refs: 6.8`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
