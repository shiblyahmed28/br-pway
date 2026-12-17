# Phase 1.4: Enforce permissions everywhere, /me permissions, authorization matrix

> Smart Inventory · Phase 1 — Organizations, users and RBAC · Previous: `phase-01-03-rbac-engine.md` · Next: `phase-01-05-org-users-roles-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 1.3 is built (see `TODO.md` → Done). The engine exists; this step makes every endpoint use it and proves it with an automated authorization matrix.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/rbac.md
- docs/API.md §3
- docs/CONCEPT.md §102, §13 (business background)

## Task
1. `core/rbac/api/permissions.py`: DRF `HasPermission(code)` and `ScopedQuerysetMixin` (filters by `effective_scope`; object outside scope → 404). Views declare `required_permission`.
2. Django system check: fails at startup if any API view lacks a declared permission (allow-list for health and schema).
3. Retrofit every endpoint from 0.3–1.3 (remove the temporary super-admin checks marked `FUTURE(1.4)`).
4. Extend `/me/`: effective permissions with scope summary per permission (for the frontend `useCan`).
5. API for roles and assignments: `/permissions/` (read), `/roles/`, `/roles/{id}/permissions/`, `/role-assignments/`, `/users/{id}/effective-access/`.
6. `backend/tests/authz/`: matrix test iterating all URL patterns × seeded roles (expected status table in code) — new URLs without an entry fail the test.

**Do not touch:** screens (1.5).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.

## Acceptance criteria
- [ ] System check fails for a view without a permission (test using a dummy view)
- [ ] Authorization matrix passes for every current URL
- [ ] `/me/` lists permissions with scope; matches `effective_scope` for the demo users
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/API.md`: permission code per endpoint
- `TODO.md`: move "1.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(rbac): 1.4 enforce permissions everywhere, /me permissions, authorization matrix` with footer `Refs: 1.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
