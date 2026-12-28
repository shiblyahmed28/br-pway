# Phase 5.2: Posting service: atomic, locked, idempotent, reversible

> Smart Inventory · Phase 5 — Inventory engine · Previous: `phase-05-01-ledger-models.md` · Next: `phase-05-03-valuation.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 5.1 is built (see `TODO.md` → Done). This step builds the one function that changes stock, `post_transaction()`, and proves it under concurrency.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/inventory.md
- docs/STRUCTURE.md (inventory engine diagram)
- docs/DECISIONS.md D-005, D-006
- docs/CONCEPT.md §38, §39, §40, §92, §93 (business background)

## Task
1. `backend/apps/inventory/services/posting.py`: `PostingRequest` dataclass (lines with item, qty + UOM, from/to location, from/to status, lot/unit refs, unit cost) and `post_transaction(request, actor, idempotency_key)`: validate hooks → convert to base UOM → create missing balance rows (INSERT … ON CONFLICT DO NOTHING) → `SELECT … FOR UPDATE` in the fixed order → availability check → write POSTED transaction, lines, movements → update balances (+ version) → allocate number (2.2) → audit → `inventory.posted` on commit. Retry once on deadlock/serialization error.
2. `reverse_transaction(txn, actor, reason)` building the exact opposite request (blocked if it would make stock negative); links both ways.
3. Set `items.has_movements` on first posting (activates the 3.2 lock).
4. `python manage.py ledger_verify` + `make ledger-verify`: rebuild balances from movements and compare (exit code ≠ 0 on mismatch).
5. import-linter contract + a test that fails if any module other than `inventory.services.posting` creates `InventoryMovement` or updates `InventoryBalance`.
6. Tests: unit, multi-process concurrency (`backend/tests/concurrency/`), hypothesis property test (random sequences keep Σ movements = balances and reserved ≤ on_hand).

**Do not touch:** valuation (5.3 — keep unit_cost/value columns at 0); documents and screens (6.x); reservations (6.5).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- One DB transaction per posting; lock balance rows in the order (warehouse, location, item, lot, unit, status); any failure writes nothing.
- Available = on_hand − reserved; reserved never exceeds on_hand; no negative stock unless the warehouse setting allows it (never for serialized items).
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.
- Quantities `NUMERIC(18,6)`, money `NUMERIC(20,6)`, JSON decimals as strings; never `float`.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.

## Acceptance criteria
- [ ] Insufficient stock → 422 `insufficient_stock` and zero rows written
- [ ] Two concurrent issues that together exceed availability → exactly one succeeds
- [ ] Negative allowed only when the warehouse setting is on, never for serialized items (tests)
- [ ] Property test passes (100+ random sequences)
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/modules/inventory.md`: business rules as built
- `TODO.md`: move "5.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(inventory): 5.2 posting service: atomic, locked, idempotent, reversible` with footer `Refs: 5.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
