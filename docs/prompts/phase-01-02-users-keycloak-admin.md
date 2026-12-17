# Phase 1.2: Users, profiles, employees, preferences, Keycloak admin adapter

> Smart Inventory · Phase 1 — Organizations, users and RBAC · Previous: `phase-01-01-organizations-backend.md` · Next: `phase-01-03-rbac-engine.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 1.1 is built (see `TODO.md` → Done). Administrators will manage users from Smart Inventory while Keycloak does the identity work underneath. This step builds the backend for users, profiles, employees and preferences.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/accounts.md
- docs/DECISIONS.md D-004
- docs/CONCEPT.md §7, §8, §12, §66 (business background)

## Task
1. `backend/core/accounts/adapters/`: `KeycloakAdminAdapter` interface (create user, update, enable/disable, execute-actions email UPDATE_PASSWORD, require TOTP, list sessions, logout user) with `HttpKeycloakAdmin` (service account `si-admin`, token cache, retries) and `MockKeycloakAdmin` (in-memory, records calls) — setting `KEYCLOAK_ADMIN_ADAPTER`.
2. Services: create user (Keycloak first, then local; if local fails, delete the Keycloak user), edit, deactivate (disable in Keycloak + end sessions), reactivate, send reset-password email. No delete endpoint.
3. Models: UserProfile (designation, phone, photo, org unit, employee link), Employee (employee_no, names bn/en, designation, org unit, phone, email, optional user, is_active), UserPreferences (language, theme, primary/background/text colours, density, saved filters JSON, dashboard layout id).
4. API: `/users/` (+ actions deactivate, reactivate, reset-password), `/employees/`, `/me/` (extend), `/me/preferences/` (PATCH).
5. `python manage.py create_super_admin --email <given by the human> --username <u>`: creates the Keycloak user with a one-time temporary password printed once in the terminal (UPDATE_PASSWORD required) and sets `is_super_admin`.
6. Seeder: employees for the demo users and 20 more employees (receivers without logins).
7. Build an adapter interface plus a `MockAdapter`; a setting chooses the implementation. The real adapter comes later.

**Do not touch:** role assignments (1.3); screens (1.5); HR sync (13.2); login history (2.1).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Keycloak owns passwords. Never store, log or display a password.
- Masters are deactivated (`is_active=False`), users are deactivated, the ledger is never deleted.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.

## Acceptance criteria
- [ ] If the local insert fails, the Keycloak user is removed (test with MockKeycloakAdmin)
- [ ] Deactivate calls disable + logout on the adapter (test)
- [ ] Preferences round-trip through `/me/preferences/`
- [ ] A test captures logs during user creation and finds no password
- [ ] Super admin bootstrap works on an empty database (command output in report)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 1.2")
- `docs/modules/accounts.md`: as built
- `docs/MANUALS.md`: super admin bootstrap steps
- `TODO.md`: move "1.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(accounts): 1.2 users, profiles, employees, preferences, keycloak admin adapter` with footer `Refs: 1.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
