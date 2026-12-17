# Phase 1.6: Phase 1 manual tests and docs check

> Smart Inventory · Phase 1 — Organizations, users and RBAC · Previous: `phase-01-05-org-users-roles-ui.md` · Next: `/audit-phase 1` then `/phase-done 1` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 1.5 is built (see `TODO.md` → Done). This step verifies Phase 1 by hand and makes the docs match the code before the phase closes.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/MANUALS.md
- docs/modules/organizations.md
- docs/modules/accounts.md
- docs/modules/rbac.md
- docs/CONCEPT.md §10, §13 (business background)

## Task
1. Add test cases to `docs/MANUALS.md`: `### Organizations`, `### Users`, `### Roles and scope` (TC-ORG-NN, TC-USR-NN, TC-RBAC-NN): steps + expected result for every screen and rule built in 1.1–1.5.
2. Run them against `make up` + `seed_demo` (use Playwright for the repeatable ones); record results in the Test run log; raise BUG-NNN rows in `TODO.md` for failures and fix them with a failing test first.
3. Compare `docs/DATABASE.md`, `docs/API.md` and the module docs with the code; fix any drift.
4. Regenerate `docs/openapi.yaml`.

**Do not touch:** new features.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.

## Acceptance criteria
- [ ] Every 1.x screen and rule has at least one manual test case
- [ ] All test cases PASS or have a BUG row with a fix
- [ ] Docs match the code (list of corrections in the report)
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/MANUALS.md`: new sections + run log
- `TODO.md`: move "1.6" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(docs): 1.6 phase 1 manual tests and docs check` with footer `Refs: 1.6`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
