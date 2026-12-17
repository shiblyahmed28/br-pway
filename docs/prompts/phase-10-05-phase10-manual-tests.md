# Phase 10.5: Phase 10 manual tests and docs check

> Smart Inventory · Phase 10 — Procurement-lite · Previous: `phase-10-04-goods-receipt-ui.md` · Next: `/audit-phase 10` then `/phase-done 10` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 10.4 is built (see `TODO.md` → Done). This step verifies procurement-lite by hand and makes the docs match the code before the phase closes.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/MANUALS.md
- docs/modules/procurement.md
- docs/CONCEPT.md §44 (business background)

## Task
1. Add test cases for every screen and rule built in phase 10 to `docs/MANUALS.md` and extend the demo script where useful.
2. Run them; log results; raise BUG rows and fix them on `fix/NNN-<slug>` branches with a failing test first (D-019).
3. Compare DATABASE.md, API.md and the module docs with the code; fix drift. Regenerate `docs/openapi.yaml`.

**Do not touch:** new features.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.

## Acceptance criteria
- [ ] Every 10.x screen and rule has a test case
- [ ] All PASS or have a fixed BUG row
- [ ] Docs match the code
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/MANUALS.md`
- `TODO.md`: move "10.5" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(docs): 10.5 phase 10 manual tests and docs check` with footer `Refs: 10.5`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
