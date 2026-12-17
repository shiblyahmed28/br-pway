# Phase 17.1: Reusable platform core packages

> Smart Inventory · Phase 17 — Platform extraction (optional) · Previous: `phase-16-03-ble-tracking.md` · Next: `/audit-phase 17` then `/phase-done 17` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 16.3 is built (see `TODO.md` → Done). Do this when a second product (e.g. HRM, document management) actually starts. Packages `backend/core/*` and the frontend shell for reuse without copying code.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/STRUCTURE.md
- docs/DECISIONS.md D-023
- docs/CONCEPT.md §5, §103, §112 (business background)

## Task
1. Python package `spectrum-platform` (core apps) and npm package `@spectrum/platform-ui` (shell, theme, i18n, auth, PermissionGate, DataTable) published to a private index.
2. Stable service interfaces + contract tests; Smart Inventory consumes the packages with no behaviour change.
3. Optional shared item catalogue across organizations of one installation (setting).
4. Template project that boots with login and RBAC.

**Do not touch:** microservices.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.

## Acceptance criteria
- [ ] Full Smart Inventory suite green on the packaged core
- [ ] Template project boots with login and RBAC
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/STRUCTURE.md`
- `docs/DECISIONS.md`
- `TODO.md`: move "17.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(core): 17.1 reusable platform core packages` with footer `Refs: 17.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
