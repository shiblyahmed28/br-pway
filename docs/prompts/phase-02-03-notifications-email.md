# Phase 2.3: Notification engine and email configuration

> Smart Inventory · Phase 2 — Audit, settings and notifications · Previous: `phase-02-02-settings-registry.md` · Next: `phase-02-04-admin-screens.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 2.2 is built (see `TODO.md` → Done). This step turns domain events into in-app notifications and emails according to configurable rules, with SMTP settings and a test button.

## ⚠️ Needs the human
- Real Gmail sending needs the app password in your local `.env` (`EMAIL_HOST_PASSWORD`). Mailpit needs nothing. Never paste the password into chat.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/notifications.md
- docs/DECISIONS.md D-014
- docs/CONCEPT.md §61, §62, §63 (business background)

## Task
1. Create `backend/core/notifications/`: EventType registry (apps register in `events.py`), NotificationRule (channels, recipients JSON: roles-in-scope, users, warehouse roles, explicit emails; throttle minutes), NotificationTemplate (event, channel, language, subject, body), Notification, NotificationDelivery.
2. Template rendering in a sandboxed Django template engine (whitelisted filters, autoescape on).
3. Fan-out: event handler (after commit) → Celery task → resolve recipients **inside the event's warehouse scope** → render per recipient language → deliver; retries with backoff; delivery log.
4. EmailConfiguration (org-level; host, port, security, user, password encrypted write-only, from, reply-to, admin BCC defaulting to `ADMIN_NOTIFICATION_EMAIL`), env fallback; `EmailAdapter` interface with SMTP implementation and an in-memory mock for tests; action `/email-config/test/` sends a test email.
5. In-app: `/notifications/` (mine, unread count, mark read).
6. Seed event types and one rule each: user created, password reset requested, role granted, login from a new device.
7. Build an adapter interface plus a `MockAdapter`; a setting chooses the implementation. The real adapter comes later.

**Do not touch:** SMS channel (13.5); inventory events (5.x onward); screens (2.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.

## Acceptance criteria
- [ ] Test email reaches Mailpit with the admin BCC (integration test)
- [ ] A role recipient whose scope lacks the event's warehouse gets nothing (test with fake warehouse ids)
- [ ] `{{ settings.SECRET_KEY }}` in a template renders nothing (test)
- [ ] Failed delivery retried then logged as FAILED (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 2.3")
- `docs/modules/notifications.md`: event catalogue as built
- `.env.example` + `docs/DEPLOY.md` if new variables
- `TODO.md`: move "2.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(notifications): 2.3 notification engine and email configuration` with footer `Refs: 2.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
