# Phase 1.5: Screens: organization, users, employees, roles, preferences

> Smart Inventory · Phase 1 — Organizations, users and RBAC · Previous: `phase-01-04-rbac-enforcement.md` · Next: `phase-01-06-phase1-manual-tests.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 1.4 is built (see `TODO.md` → Done). This step builds the first real screens on top of 1.1–1.4 and connects the shell's organization switcher, menu gating and server-side preferences.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/organizations.md
- docs/modules/accounts.md
- docs/modules/rbac.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §10, §12, §66 (business background)

## Task
1. Shared components in `frontend/src/components/`: `DataTable` (server-side paging/sort/filter, column chooser), `FilterBar`, `StatusTag`, `PermissionGate`, `ConfirmDangerous` (type-to-confirm), form helpers (antd Form + zod).
2. `frontend/src/auth/useCan.ts` from `/me/` permissions; menu items filtered by permission (convenience only).
3. Organization switcher in the header (lists memberships, sets `X-Organization-Id`, persists choice).
4. `features/organizations/`: organization profile & branding (logo, brand colour with live contrast check), org unit tree page.
5. `features/accounts/`: users list (filters by status/role), user form, user detail with tabs Profile · Memberships · Roles (assignments with scope chips) · Sessions (placeholder until 2.4); employees list/form; My profile; Preferences (theme, colours with contrast check, language, density) synced to `/me/preferences/` and migrated from localStorage on first login.
6. `features/rbac/`: roles list and role editor (grouped permission checklist with SENSITIVE marks, assignments card) like `theme.html#roles`.
7. Playwright spec: admin creates a user → reset email arrives in Mailpit → user sets a password → logs in; admin assigns a role; menu changes.
8. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** audit/sessions screens (2.4); settings screens (2.4); warehouse scope chips beyond org/org-unit (4.3).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.

## Acceptance criteria
- [ ] Org switcher changes the data shown (two demo organizations)
- [ ] Role editor saves permissions; can't-grant errors shown in the current language
- [ ] Preferences follow the user to another browser
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/modules/accounts.md`, `docs/modules/rbac.md`: Screens tables
- `TODO.md`: move "1.5" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(accounts): 1.5 screens: organization, users, employees, roles, preferences` with footer `Refs: 1.5`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
