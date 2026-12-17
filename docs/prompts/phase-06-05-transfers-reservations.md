# Phase 6.5: Reservations and transfers with in-transit (backend)

> Smart Inventory · Phase 6 — Stock documents and transfers · Previous: `phase-06-04-stock-documents-ui.md` · Next: `phase-06-06-transfers-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 6.4 is built (see `TODO.md` → Done). This step builds the reservation service (requisitions reuse it later) and inter-warehouse transfers with goods on the road.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/inventory.md (transfer diagram)
- docs/DECISIONS.md B9, B12
- docs/CONCEPT.md §51, §54 (business background)

## Task
1. `services/reservations.py`: reserve, release, consume (inside posting), expire (beat task); same locks as posting; Reserved ≤ On hand.
2. StockTransfer + lines: create, optional one-step approval (`# FUTURE(9.1)`), reserve on approval, dispatch (TRANSFER_DISPATCH to the destination's IN_TRANSIT location), receive partial/full (TRANSFER_RECEIVE), discrepancy resolution (write-off LOST via ADJUSTMENT, or return to source), close, cancel (releases).
3. Scope: dispatch needs scope on source, receive on destination; both sides can view.
4. API `/stock-transfers/` (+ approve, dispatch, receive, resolve-discrepancy, cancel), `/reservations/`, in-transit selector. Events transfer.dispatched / received / discrepancy.

**Do not touch:** screens (6.6); multi-step approval (9.1); gate pass (12.5).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- One DB transaction per posting; lock balance rows in the order (warehouse, location, item, lot, unit, status); any failure writes nothing.
- Available = on_hand − reserved; reserved never exceeds on_hand; no negative stock unless the warehouse setting allows it (never for serialized items).
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.

## Acceptance criteria
- [ ] Dispatch 10, receive 6, write off 4 → balances and in-transit correct (test)
- [ ] Concurrent reservations never exceed on hand (test)
- [ ] User scoped only to the source cannot receive (404)
- [ ] Cancel after approval releases the reservation
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 6.5")
- `docs/modules/inventory.md`
- `TODO.md`: move "6.5" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(inventory): 6.5 reservations and transfers with in-transit (backend)` with footer `Refs: 6.5`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
