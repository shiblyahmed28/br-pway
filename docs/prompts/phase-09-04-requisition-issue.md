# Phase 9.4: Reserve on approval, issue against requisition, collection, handover

> Smart Inventory · Phase 9 — Approvals, requisitions and custody · Previous: `phase-09-03-requisitions-entitlements.md` · Next: `phase-09-05-requisitions-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 9.3 is built (see `TODO.md` → Done). Approved requests hold stock; the store issues against them (partly or fully); the requester collects at an agreed time and confirms receipt.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/workflow.md
- docs/modules/inventory.md
- docs/CONCEPT.md §51, §52 (business background)

## Task
1. Approval callback: reserve the approved quantity per line through the reservation service; shortage handling per setting (approve partially, or approve and wait).
2. Issue against requisition: pick lines/locations/lots/units (scan supported) → ISSUE consuming the reservation; PARTIALLY_ISSUED / COMPLETED; never above the approved quantity.
3. Collection slots set by the store, chosen by the requester; reminders.
4. Handover confirmation: one-time code to the requester (in-app + email now; SMS in 13.5), or PIN, or signature/photo attachment; wrong code audited.
5. Expiry: not collected after N days (`workflow.reservation_expiry_days`) → EXPIRED, reservations released, notifications.
6. Printable Requisition & Issue Note (simple bilingual HTML/PDF now; templates in 13.3). Reports: outstanding requisitions, issued vs requested, entitlement usage.

**Do not touch:** SMS OTP (13.5); print template editor (13.3); screens (9.5).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- Available = on_hand − reserved; reserved never exceeds on_hand; no negative stock unless the warehouse setting allows it (never for serialized items).
- One DB transaction per posting; lock balance rows in the order (warehouse, location, item, lot, unit, status); any failure writes nothing.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.

## Acceptance criteria
- [ ] Approval reserves; cancel releases; issue consumes exactly (tests)
- [ ] Two store keepers issuing the same line concurrently cannot exceed the approved quantity (test)
- [ ] Expiry releases the remaining reservation (test)
- [ ] Wrong handover code rejected and audited
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 9.4")
- `docs/modules/workflow.md`
- `TODO.md`: move "9.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(workflow): 9.4 reserve on approval, issue against requisition, collection, handover` with footer `Refs: 9.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
