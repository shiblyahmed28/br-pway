# Phase 2.5: Phase 2 manual tests and docs check

> Smart Inventory · Phase 2 — Audit, settings and notifications · Previous: `phase-02-04-admin-screens.md` · Next: `/audit-phase 2` then `/phase-done 2` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 2.4 is built (see `TODO.md` → Done). This step verifies Phase 2 by hand and makes the docs match the code before the phase closes.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/MANUALS.md
- docs/modules/audit.md
- docs/modules/settings_registry.md
- docs/modules/notifications.md
- docs/CONCEPT.md §81 (business background)

## Task
1. Add `### Audit and sessions`, `### Master Settings`, `### Notifications` test cases (TC-AUD-NN, TC-SET-NN, TC-NTF-NN) to `docs/MANUALS.md`.
2. Run them; log results; raise and fix BUG rows (failing test first).
3. Compare DATABASE.md, API.md and module docs with the code; fix drift.
4. Regenerate `docs/openapi.yaml`.

**Do not touch:** new features.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.

## Acceptance criteria
- [ ] Every 2.x screen and rule has a manual test case
- [ ] All PASS or have a fixed BUG row
- [ ] Docs match the code
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/MANUALS.md`
- `TODO.md`: move "2.5" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(docs): 2.5 phase 2 manual tests and docs check` with footer `Refs: 2.5`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
