# Phase 12.4: Damage, quarantine, condemnation and disposal

> Smart Inventory · Phase 12 — Warehouse operations · Previous: `phase-12-03-physical-audit-ui.md` · Next: `phase-12-05-gate-pass.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 12.3 is built (see `TODO.md` → Done). This step handles damaged and unserviceable stock formally, from report to disposal. Module flag `condemnation`.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/warehouse_ops.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §50 (business background)

## Task
1. Damage report → STATUS_CHANGE to DAMAGED with photos and cause; quarantine release/reject actions.
2. Condemnation proposal (items/units, reason, book value), board members (engine ALL_REQUIRED), decision → DISPOSAL_PENDING status.
3. Disposal lot (auction / scrap / transfer / destroy), buyer party, proceeds → DISPOSAL transaction.
4. Screens and reports: damaged stock, condemned stores register, disposal proceeds.
5. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** auction management (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.

## Acceptance criteria
- [ ] Disposal reduces stock and records proceeds (test)
- [ ] One board rejection rejects the proposal (test)
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 12.4")
- `docs/modules/warehouse_ops.md`
- `TODO.md`: move "12.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(warehouse_ops): 12.4 damage, quarantine, condemnation and disposal` with footer `Refs: 12.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
