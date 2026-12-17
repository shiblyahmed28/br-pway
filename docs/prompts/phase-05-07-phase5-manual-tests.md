# Phase 5.7: Phase 5 manual tests and docs check

> Smart Inventory · Phase 5 — Inventory engine · Previous: `phase-05-06-stock-enquiry-ui.md` · Next: `/audit-phase 5` then `/phase-done 5` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 5.6 is built (see `TODO.md` → Done). This step verifies Phase 5 and the ledger tools.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/MANUALS.md
- docs/modules/inventory.md
- docs/CONCEPT.md §40 (business background)

## Task
1. Add `### Ledger and stock enquiry` test cases (TC-LED-NN), including running `make ledger-verify`.
2. Run, log, fix BUG rows with failing tests first.
3. Fix doc drift; regenerate `docs/openapi.yaml`.

**Do not touch:** new features.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.

## Acceptance criteria
- [ ] Every 5.x rule has a test case
- [ ] All PASS or have a fixed BUG row
- [ ] Docs match the code
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/MANUALS.md`
- `TODO.md`: move "5.7" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(docs): 5.7 phase 5 manual tests and docs check` with footer `Refs: 5.7`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
