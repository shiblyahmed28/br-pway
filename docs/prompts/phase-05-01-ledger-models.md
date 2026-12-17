# Phase 5.1: Ledger models, statuses, triggers and constraints

> Smart Inventory · Phase 5 — Inventory engine · Previous: `phase-04-04-phase4-manual-tests.md` · Next: `phase-05-02-posting-service.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 4.4 is built (see `TODO.md` → Done). This step creates the ledger tables and their database protections. The posting service comes in 5.2; nothing writes stock yet.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/inventory.md
- docs/DATABASE.md §4, §7, §8
- docs/DECISIONS.md D-005, D-022
- docs/CONCEPT.md §36, §37, §38, §39, §50 (business background)

## Task
1. Create `backend/apps/inventory/` with `models/` package: InventoryStatus (seed AVAILABLE, IN_TRANSIT, DAMAGED, QUARANTINED, LOST, EXPIRED, RETURNED, DISPOSED with counts_as_stock / available_for_issue; orgs may add), InventoryTransaction (number, txn_type, state DRAFT/POSTED/REVERSED/CANCELLED, source doc, warehouse, counterparty party, reason code, posted_at/by, reverses/reversed_by, idempotency_key), TransactionLine, InventoryMovement, InventoryBalance (unique NULLS NOT DISTINCT on org, warehouse, location, item, lot, unit, status; lot/unit nullable — tables arrive in 5.4).
2. Constraints: `reserved >= 0`, `reserved <= on_hand`, quantities > 0 on lines; `on_hand >= 0` enforced by CHECK unless the row's warehouse allows negative stock (implement as a CHECK on a denormalised `allow_negative` flag copied at posting).
3. Triggers (RunSQL with reverse): `prevent_mutation()` on inventory_movements; on inventory_transactions allow only the POSTED→REVERSED change of `state` and `reversed_by_id`.
4. Indexes: (organization, item, warehouse, posted_at) and BRIN(posted_at) on movements; (organization, warehouse, item) and partial `on_hand > 0` on balances.
5. Adjustment reason codes (configurable list) and register inventory event types (`inventory.posted`, `inventory.reversed`, `inventory.negative_stock_warning`).
6. Register setting `inventory.allow_negative_stock` (org, warehouse; default false).

**Do not touch:** the posting service (5.2); valuation (5.3); lots/units (5.4); any API.

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- Available = on_hand − reserved; reserved never exceeds on_hand; no negative stock unless the warehouse setting allows it (never for serialized items).
- Quantities `NUMERIC(18,6)`, money `NUMERIC(20,6)`, JSON decimals as strings; never `float`.

## Acceptance criteria
- [ ] Raw SQL UPDATE and DELETE on inventory_movements fail (tests)
- [ ] Raw SQL UPDATE of a POSTED transaction's amount fails; POSTED→REVERSED link succeeds (tests)
- [ ] CHECK violations raised for reserved > on_hand and negative on_hand (tests)
- [ ] `make migrate-check` passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 5.1")
- `docs/modules/inventory.md`
- `TODO.md`: move "5.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(inventory): 5.1 ledger models, statuses, triggers and constraints` with footer `Refs: 5.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
