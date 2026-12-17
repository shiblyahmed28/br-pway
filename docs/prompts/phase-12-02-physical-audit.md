# Phase 12.2: Physical audit / stock verification and cycle counts (backend)

> Smart Inventory · Phase 12 — Warehouse operations · Previous: `phase-12-01-putaway.md` · Next: `phase-12-03-physical-audit-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 12.1 is built (see `TODO.md` → Done). This step counts stock reliably and posts corrections only after approval.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/warehouse_ops.md
- docs/DECISIONS.md B13
- docs/CONCEPT.md §55, §56 (business background)

## Task
1. StockAudit (scope warehouse/location subtree/category, blind option, freeze setting), assignments (auditors, areas), expected snapshot at start, StockAuditLine (counted, variance qty/value, recount), recount on variance threshold, notes/photos.
2. Movements after the snapshot are added to expected (no false variances).
3. Approval through the engine → AUDIT_ADJUSTMENT for approved variances only; printable bilingual verification sheets and discrepancy statement.
4. CycleCountPlan by ABC class (A monthly, B quarterly, C yearly — settings) generating audits automatically.

**Do not touch:** screens (12.3); RFID-assisted counting (16.2).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.

## Acceptance criteria
- [ ] Approved variance posts exactly the difference (test)
- [ ] Movement after the snapshot produces no false variance (test)
- [ ] Auditor out of scope cannot count (404)
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 12.2")
- `docs/modules/warehouse_ops.md`
- `TODO.md`: move "12.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(warehouse_ops): 12.2 physical audit / stock verification and cycle counts (backend)` with footer `Refs: 12.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
