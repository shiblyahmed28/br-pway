# Phase 5.5: Stock enquiry, ledger, bin card and reverse APIs

> Smart Inventory · Phase 5 — Inventory engine · Previous: `phase-05-04-lots-units-identifiers.md` · Next: `phase-05-06-stock-enquiry-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 5.4 is built (see `TODO.md` → Done). This step exposes the ledger read side to the API, always through the scope engine.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/inventory.md
- docs/modules/rbac.md
- docs/CONCEPT.md §39, §102 (business background)

## Task
1. Selectors (scope-aware): stock enquiry (filters item, category, warehouse, location subtree, lot, status, expiry window; on hand / reserved / available; value only with `view_value`), totals computed after scope filtering, bin card (running balance per warehouse, date range), movements (cursor pagination).
2. API: `/stock/`, `/stock/available/`, `/movements/`, `/items/{id}/bin-card/`, `/transactions/` (list/detail), `/transactions/{id}/reverse/` (permission `inventory.transaction.reverse`, Idempotency-Key).

**Do not touch:** screens (5.6); document endpoints (6.x).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.

## Acceptance criteria
- [ ] Bin card running balance equals the balance table (test)
- [ ] Enquiry totals exclude out-of-scope warehouses (test with Sumi/Abul fixtures)
- [ ] Ledger list uses cursor pagination
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `TODO.md`: move "5.5" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(inventory): 5.5 stock enquiry, ledger, bin card and reverse apis` with footer `Refs: 5.5`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
