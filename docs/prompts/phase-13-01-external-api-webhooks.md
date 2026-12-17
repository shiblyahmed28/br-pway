# Phase 13.1: External REST API, ID mappings, webhooks

> Smart Inventory · Phase 13 — Integration and customization · Previous: `phase-12-06-phase12-manual-tests.md` · Next: `phase-13-02-accounting-hr.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 12.6 is built (see `TODO.md` → Done). This step lets other systems exchange master data and read stock safely, using the same authorization engine as people.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/integration.md
- docs/API.md
- docs/DECISIONS.md B19
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §89, §90, §94 (business background)

## Task
1. Create `backend/apps/integration/`: IntegrationSystem ↔ Keycloak confidential client (created via the Admin API adapter) with a role assignment (permissions + scope).
2. `/ext/v1/`: items (read + upsert by external id), categories, UOMs, suppliers, parties, warehouses (read), stock balances/available (read); per-client rate limits.
3. ExternalIdMapping (system, entity, external id ↔ internal id); `/ext/v1/changes?since=` cursor polling.
4. Webhooks: endpoints per system, event subscriptions, HMAC-SHA256 signature, retries with backoff (no retry on 410), delivery log, replay; `WebhookSender` adapter.
5. Screens: API clients, webhooks, delivery log; integrator docs page.
6. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.
7. Build an adapter interface plus a `MockAdapter`; a setting chooses the implementation. The real adapter comes later.

**Do not touch:** stock writes from outside; message brokers.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.
- No secret in code, docs or tests. Secrets saved in the DB are encrypted and write-only in the API. Real values live only in `.env`.

## Acceptance criteria
- [ ] Client scoped to WH-A cannot read WH-B stock (test)
- [ ] Webhook signature verifiable; retried on 500; stopped on 410 (tests)
- [ ] Upsert by external id is idempotent (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 13.1")
- `docs/modules/integration.md`
- `TODO.md`: move "13.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(integration): 13.1 external rest api, id mappings, webhooks` with footer `Refs: 13.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
