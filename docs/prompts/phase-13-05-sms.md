# Phase 13.5: SMS channel and SMS one-time codes

> Smart Inventory · Phase 13 — Integration and customization · Previous: `phase-13-04-profiles-search-subscriptions.md` · Next: `phase-13-06-phase13-manual-tests.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 13.4 is built (see `TODO.md` → Done). This step adds SMS as a notification and handover-code channel without tying the product to one provider. Module flag `sms`.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/notifications.md
- docs/DECISIONS.md B16
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §61 (business background)

## Task
1. `SmsAdapter` interface (send, status, balance) in `core/notifications/adapters/`: MockSmsAdapter, a generic HTTP template adapter, and adapters for two current Bangladeshi gateways (REQUIREMENTS Q5 — pick documented providers, record a D-entry).
2. Encrypted write-only credentials, test SMS action, Unicode segment count and cost estimate.
3. SMS channel in notification rules/templates (short bn/en); handover codes (9.4) via SMS.
4. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.
5. Build an adapter interface plus a `MockAdapter`; a setting chooses the implementation. The real adapter comes later.

**Do not touch:** Keycloak SMS MFA (FUTURE); WhatsApp (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.
- Client differences are settings/custom fields/templates/profiles — never `if client == …` code.

## Acceptance criteria
- [ ] Bangla message segment count correct (test)
- [ ] Provider failure retried and logged; secrets never logged (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 13.5")
- `docs/modules/notifications.md`
- `TODO.md`: move "13.5" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(notifications): 13.5 sms channel and sms one-time codes` with footer `Refs: 13.5`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
