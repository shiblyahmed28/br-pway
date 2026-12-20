# Phase 10.2: Purchase orders with revisions

> Smart Inventory · Phase 10 — Procurement-lite · Previous: `phase-10-01-purchase-requisitions.md` · Next: `phase-10-03-goods-receipt.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 10.1 is built (see `TODO.md` → Done). This step records what was ordered from whom and at what price, with full revision history.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/procurement.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §24 (business background)

## Task
1. PurchaseOrder + lines (item, qty in purchase UOM, unit price, informational tax, delivery date/warehouse), supplier, e-GP/contract number, terms; states per the module doc; short-close with reason.
2. Approval through the engine; revisions create a new version with diff and reason (re-approval if value increases).
3. PO print (simple bilingual PDF now; template in 13.3); optional email to supplier; dues-in / pending deliveries report.
4. Screens list/form/detail with revision history.
5. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** invoices and payments (out of scope); supplier portal (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Quantities `NUMERIC(18,6)`, money `NUMERIC(20,6)`, JSON decimals as strings; never `float`.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.

## Acceptance criteria
- [ ] Revision keeps history and re-approval rule (test)
- [ ] A PO with receipts cannot be cancelled, only short-closed (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 10.2")
- `docs/modules/procurement.md`
- `TODO.md`: move "10.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(procurement): 10.2 purchase orders with revisions` with footer `Refs: 10.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
