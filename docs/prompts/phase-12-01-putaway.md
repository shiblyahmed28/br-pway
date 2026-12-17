# Phase 12.1: Putaway rules and suggestions

> Smart Inventory · Phase 12 — Warehouse operations · Previous: `phase-11-03-phase11-manual-tests.md` · Next: `phase-12-02-physical-audit.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 11.3 is built (see `TODO.md` → Done). This step suggests where incoming stock should go, respecting capacity, and records overrides.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/warehouse_ops.md
- docs/modules/warehouses.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §57, §58, §17 (business background)

## Task
1. Create `backend/apps/warehouse_ops/`: PutawayRule (priority, criteria item/category/type/lot/supplier, target location/subtree/level, strategy fixed / consolidate same item / nearest empty / by capacity), PutawayDecision (suggested vs actual, override reason required when different).
2. Suggestion service used by stock in, GRN, transfer receive and mass stock-in; same-warehouse location move as an internal movement in one transaction.
3. Rule admin screen with 'test a rule' preview; suggestions shown on receiving screens.
4. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** slotting optimisation, AI putaway (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.

## Acceptance criteria
- [ ] Highest-priority matching rule wins (test)
- [ ] Full hard-capacity location skipped (test)
- [ ] Override without reason → 400
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 12.1")
- `docs/modules/warehouse_ops.md`
- `TODO.md`: move "12.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(warehouse_ops): 12.1 putaway rules and suggestions` with footer `Refs: 12.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
