# Phase 10.1: Purchase requisitions

> Smart Inventory · Phase 10 — Procurement-lite · Previous: `phase-09-07-phase9-manual-tests.md` · Next: `phase-10-02-purchase-orders.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 9.7 is built (see `TODO.md` → Done). This step turns low-stock signals and staff needs into approved purchase requests. Module flag `procurement`. No tendering (public bodies use e-GP).

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/procurement.md
- docs/DECISIONS.md D-020
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §59 (business background)

## Task
1. Create `backend/apps/procurement/`: PurchaseRequisition + lines (item, qty, estimated cost, required date, justification), from selected reorder events or manual; linked reorder events resolve when ordered.
2. Approval through the 9.1 engine with value-based conditions; e-GP package/APP reference field (informational).
3. API `/purchase-requisitions/` behind `require_module('procurement')`; screens list/form/detail; 'Create PR' button on reorder events and low-stock widget.
4. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** purchase orders (10.2); budget control (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.

## Acceptance criteria
- [ ] PR from reorder events links and later resolves them (test)
- [ ] Value-based approval routing (test)
- [ ] Module flag off → menus hidden and endpoints 404
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 10.1")
- `docs/modules/procurement.md`
- `TODO.md`: move "10.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(procurement): 10.1 purchase requisitions` with footer `Refs: 10.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
