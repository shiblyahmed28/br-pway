# Phase 11.1: Dispatch orders, picking, packing, challan, proof of delivery (backend)

> Smart Inventory · Phase 11 — Outbound dispatch · Previous: `phase-10-05-phase10-manual-tests.md` · Next: `phase-11-02-dispatch-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 10.5 is built (see `TODO.md` → Done). This step ships goods to customers or project sites without invoicing. Module flag `outbound`.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/outbound.md
- docs/DECISIONS.md D-020
- docs/CONCEPT.md §46, §47 (business background)

## Task
1. Create `backend/apps/outbound/`: DispatchOrder + lines to a party (CUSTOMER/site); confirm reserves; PickList grouped by location path (scan confirms each pick; wrong unit/lot rejected); Package; dispatch → ISSUE + DeliveryChallan; ProofOfDelivery (receiver, time, signature/photo); customer return → RETURN with inspection.
2. API `/dispatch-orders/` (+ confirm, pick, pack, dispatch, deliver, cancel), `/delivery-challans/`; reports dispatches by customer/site, pending deliveries.

**Do not touch:** screens (11.2); pricing, invoicing, route planning (out of scope / FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- Available = on_hand − reserved; reserved never exceeds on_hand; no negative stock unless the warehouse setting allows it (never for serialized items).
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.

## Acceptance criteria
- [ ] Confirm reserves; dispatch consumes; cancel releases (tests)
- [ ] Wrong unit picked → rejected (test)
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 11.1")
- `docs/modules/outbound.md`
- `TODO.md`: move "11.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(outbound): 11.1 dispatch orders, picking, packing, challan, proof of delivery (backend)` with footer `Refs: 11.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
