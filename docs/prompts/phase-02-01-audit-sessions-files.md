# Phase 2.1: Audit log, login history, sessions, force logout, attachments (backend)

> Smart Inventory · Phase 2 — Audit, settings and notifications · Previous: `phase-01-06-phase1-manual-tests.md` · Next: `phase-02-02-settings-registry.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 1.6 is built (see `TODO.md` → Done). This step makes everything traceable and lets admins end sessions; it also adds secure attachments for any record.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/audit.md
- docs/DATABASE.md §2, §7 (triggers)
- docs/CONCEPT.md §9, §80, §81, §82 (business background)

## Task
1. Create `backend/core/audit/`: AuditLog model, shared Postgres function `prevent_mutation()` + trigger on `audit_logs` (RunSQL with reverse), Python save/delete guard, `services.record(actor, action, obj, changes, request)` masking secret fields.
2. Call `audit.record` from every existing service (organizations, users, roles, assignments).
3. LoginEvent model + Celery task pulling Keycloak events through a `KeycloakEventsAdapter` (mock + HTTP) every 5 minutes, dedup by event id, UA parsed into browser/OS/device; optional offline GeoLite file if present (no external calls).
4. ApiSession keyed by Keycloak `sid` (throttled last-seen update in the auth class); force logout (one session or all of a user) via Keycloak Admin API + Redis deny list by `sid` until expiry; the auth class rejects denied `sid`s.
5. Create `backend/core/files/`: Attachment model, upload with allowed types/size (settings defaults), content sniffing, sha256, 5-minute signed download URL after a scope check on the owner object.
6. API: `/audit-logs/`, `/login-events/`, `/sessions/` (+ force-logout), `/attachments/` (+ download-url).
7. Build an adapter interface plus a `MockAdapter`; a setting chooses the implementation. The real adapter comes later.

**Do not touch:** screens (2.4); virus scanning (14.2); S3 storage (14.3); inventory posting audit (5.2).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.

## Acceptance criteria
- [ ] Raw SQL UPDATE/DELETE on audit_logs fails (test)
- [ ] Secrets masked in audit `changes` (test)
- [ ] Event sync twice → no duplicates (test)
- [ ] Force-logged-out token rejected on the next request (test)
- [ ] Attachment URL expires; other-organization user gets 404 (tests)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 2.1")
- `docs/modules/audit.md`: as built
- `TODO.md`: move "2.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(audit): 2.1 audit log, login history, sessions, force logout, attachments (backend)` with footer `Refs: 2.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
