# Phase 6.2: Stock in and stock out documents (backend)

> Smart Inventory · Phase 6 — Stock documents and transfers · Previous: `phase-06-01-opening-stock.md` · Next: `phase-06-03-returns-adjustments.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 6.1 is built (see `TODO.md` → Done). This step adds the everyday receipt and issue documents, each a thin layer over the posting service.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/inventory.md
- docs/CONCEPT.md §44, §46, §47 (business background)

## Task
1. Document services `stock_in.py` (RECEIPT from supplier/party; lot/unit capture; default or receiving location; cost; attachments) and `stock_out.py` (ISSUE to any receiver type; purpose; location pick; available hints).
2. Drafts are editable and reserve nothing; Post calls `post_transaction`; corrections only by reversal.
3. Validation inside posting: location status (`can_post_to`), capacity (soft warn / hard block), `is_item_allowed`, warehouse status.
4. API: `/stock-in/`, `/stock-out/` (+ `post` action with Idempotency-Key, If-Match on drafts).
5. Event types `inventory.received`, `inventory.issued`.

**Do not touch:** screens (6.4); requisition issue (9.4); GRN (10.3); scan entry (7.2).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- One DB transaction per posting; lock balance rows in the order (warehouse, location, item, lot, unit, status); any failure writes nothing.
- Available = on_hand − reserved; reserved never exceeds on_hand; no negative stock unless the warehouse setting allows it (never for serialized items).
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.

## Acceptance criteria
- [ ] Blocked location and disallowed item rejected (tests)
- [ ] Hard capacity exceeded rejected; soft returns a warning (tests)
- [ ] Draft edit with a stale version → 412
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `TODO.md`: move "6.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(inventory): 6.2 stock in and stock out documents (backend)` with footer `Refs: 6.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
