# Phase 4.4: Phase 4 manual tests and docs check

> Smart Inventory · Phase 4 — Warehouses · Previous: `phase-04-03-warehouses-ui.md` · Next: `/audit-phase 4` then `/phase-done 4` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 4.3 is built (see `TODO.md` → Done). This step verifies Phase 4 by hand, including the scope test cases in MANUALS.md.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/MANUALS.md (TC-SCOPE)
- docs/modules/warehouses.md
- docs/modules/rbac.md
- docs/CONCEPT.md §15 (business background)

## Task
1. Add `### Warehouses` test cases (TC-WH-NN); run TC-SCOPE-01 and -02.
2. Run, log, fix BUG rows with failing tests first.
3. Fix doc drift; regenerate `docs/openapi.yaml`.

**Do not touch:** new features.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.

## Acceptance criteria
- [ ] Every 4.x screen and rule has a manual test case
- [ ] TC-SCOPE-01/02 PASS
- [ ] Docs match the code
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/MANUALS.md`
- `TODO.md`: move "4.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(docs): 4.4 phase 4 manual tests and docs check` with footer `Refs: 4.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
