# Phase 10.3: Goods receipt against PO, inspection, supplier returns (backend)

> Smart Inventory · Phase 10 — Procurement-lite · Previous: `phase-10-02-purchase-orders.md` · Next: `phase-10-04-goods-receipt-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 10.2 is built (see `TODO.md` → Done). This step receives what was ordered, inspects it, puts accepted goods into stock at the PO cost and sends rejected goods back.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/procurement.md
- docs/modules/inventory.md
- docs/CONCEPT.md §44, §50 (business background)

## Task
1. GoodsReceipt (PO, supplier, challan/invoice refs, vehicle) + lines (ordered, received, accepted, rejected), lot/unit capture; excess tolerance setting; short receipts keep the PO open.
2. Inspection (required/optional per item type setting): accepted → RECEIPT to AVAILABLE at the PO unit price converted to base UOM; rejected → QUARANTINED; inspection attachment.
3. SupplierReturn → ISSUE to the supplier party from QUARANTINED; updates PO/GRN; reports receipts against PO, rejection rate by supplier.
4. API `/goods-receipts/` (+ inspect, post), `/supplier-returns/`.

**Do not touch:** screens (10.4); landed cost (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- One DB transaction per posting; lock balance rows in the order (warehouse, location, item, lot, unit, status); any failure writes nothing.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.
- Quantities `NUMERIC(18,6)`, money `NUMERIC(20,6)`, JSON decimals as strings; never `float`.

## Acceptance criteria
- [ ] Partial GRN updates PO state (test)
- [ ] Rejected quantity is in QUARANTINED and not available (test)
- [ ] Valuation uses the PO price (test)
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 10.3")
- `docs/modules/procurement.md`
- `TODO.md`: move "10.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(procurement): 10.3 goods receipt against po, inspection, supplier returns (backend)` with footer `Refs: 10.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
