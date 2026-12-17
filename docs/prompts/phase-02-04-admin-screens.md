# Phase 2.4: Screens: audit, sessions, Master Settings, notifications

> Smart Inventory · Phase 2 — Audit, settings and notifications · Previous: `phase-02-03-notifications-email.md` · Next: `phase-02-05-phase2-manual-tests.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 2.3 is built (see `TODO.md` → Done). This step builds the admin screens for 2.1–2.3 and the notification bell.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/audit.md
- docs/modules/settings_registry.md
- docs/modules/notifications.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §67, §81, §9 (business background)

## Task
1. `features/audit/`: audit log viewer (filters, before/after diff), login history (mine + admin), active sessions (mine + admin) with Force logout; `components/AttachmentList` + `AuditTrail` (reused on every detail page).
2. `features/settings_registry/`: Master Settings generated from definitions, grouped by module, showing the effective value and its source level, level selector, reset to inherited, write-only secret inputs — like `theme.html#settings`; Modules page; Terminology page; Number series page (basic).
3. `features/notifications/`: header bell with unread count and drawer list, notifications page, rule list/editor, template editor with preview, Email settings with **Send test email**.
4. Terminology overlay merged into i18n at login.
5. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** numbering admin polish (13.3); SMS settings (13.5).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.

## Acceptance criteria
- [ ] Changing a setting at organization level shows the new source level and takes effect
- [ ] Send test email shows success and the mail is in Mailpit (Playwright)
- [ ] Force logout of another session logs that browser out (Playwright, two contexts)
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- module docs: Screens tables
- `TODO.md`: move "2.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(settings_registry): 2.4 screens: audit, sessions, master settings, notifications` with footer `Refs: 2.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
