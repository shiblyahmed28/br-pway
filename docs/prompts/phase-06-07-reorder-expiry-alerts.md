# Phase 6.7: Reorder events, expiry alerts, low-stock notifications

> Smart Inventory · Phase 6 — Stock documents and transfers · Previous: `phase-06-06-transfers-ui.md` · Next: `phase-06-08-phase6-manual-tests.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 6.6 is built (see `TODO.md` → Done). This step warns people before stock runs out or expires.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/inventory.md
- docs/modules/notifications.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §59, §60 (business background)

## Task
1. Handler on `inventory.posted` (after commit, never blocks posting): if available ≤ reorder point for (item, warehouse) and no OPEN event → create ReorderEvent (partial unique index) and emit `inventory.low_stock`; resolve when available rises above.
2. Daily task emitting `inventory.expiring` for lots within N days (setting).
3. Seed notification rules: low stock → Store In-Charge role in scope + admin BCC; expiring → same.
4. API `/reorder-events/` (+ acknowledge); screen: reorder events list.
5. Extend the reference-scenario test with stock: Pen 100 at WH-A, 200 at WH-B → Sumi's enquiry total 300, WH-C absent.
6. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** purchase requisition from reorder (10.1); AI suggestions (15.1).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.

## Acceptance criteria
- [ ] Reorder event created once despite many postings; resolved after a receipt (tests)
- [ ] Low-stock email in Mailpit only for in-scope recipients (test)
- [ ] Scenario test with stock passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 6.7")
- `docs/modules/notifications.md`: new events
- `TODO.md`: move "6.7" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(inventory): 6.7 reorder events, expiry alerts, low-stock notifications` with footer `Refs: 6.7`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
