# Phase 2.2: Master Settings registry, module flags, terminology, number series

> Smart Inventory · Phase 2 — Audit, settings and notifications · Previous: `phase-02-01-audit-sessions-files.md` · Next: `phase-02-03-notifications-email.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 2.1 is built (see `TODO.md` → Done). This step makes the product configurable without code: settings with inheritance, module flags, terminology overrides and gap-free numbering.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/settings_registry.md
- docs/DECISIONS.md D-009, D-015
- docs/CONCEPT.md §67, §68, §97 (business background)

## Task
1. Create `backend/core/settings_registry/`: SettingDefinition registry (each app's `settings_defs.py`), SettingValue (level SYSTEM/ORG/WAREHOUSE/ITEM; warehouse/item FKs nullable — enforce once those tables exist), resolver `get(key, org=, warehouse=, item=)` (item → warehouse → org → system → default) with Redis cache + version bump; secret values via `EncryptedTextField`, write-only in the API.
2. FeatureFlag (module flags: procurement, outbound, custody, gate_pass, condemnation, rfid, ble, ai, sms — off where not built) + DRF helper `require_module('x')` returning 404 when off.
3. TerminologyOverride (key → text_en/text_bn) served by `/terminology/` for the frontend i18n overlay.
4. NumberSeries + `next_number(org, doc_type, date)` with row lock and fiscal-year reset; pattern tokens `{PREFIX}`, `{FY}`, `{YYYY}`, `{SEQ:n}`.
5. API: `/settings/` (resolved view with source level), `/settings/{key}/` (PUT at a level), `/feature-flags/`, `/terminology/`, `/number-series/`. Every change audited.
6. Register the first definitions (e.g. `org.date_format`, `org.bangla_digits`, `files.max_upload_mb`, `files.allowed_types`).

**Do not touch:** notifications (2.3); screens (2.4); numbering admin polish (13.3).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Client differences are settings/custom fields/templates/profiles — never `if client == …` code.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.

## Acceptance criteria
- [ ] Precedence across the four levels (test)
- [ ] Secret setting: stored encrypted, returned masked (tests)
- [ ] Number series gap-free under 20 concurrent allocations (TransactionTestCase with threads)
- [ ] Disabled module → its endpoints 404 (test with a dummy flag)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 2.2")
- `docs/modules/settings_registry.md`: definitions table
- `TODO.md`: move "2.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(settings_registry): 2.2 master settings registry, module flags, terminology, number series` with footer `Refs: 2.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
