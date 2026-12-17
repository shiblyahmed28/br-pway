# Phase 6.3: Returns with inspection, adjustments, status changes (backend)

> Smart Inventory · Phase 6 — Stock documents and transfers · Previous: `phase-06-02-stock-in-out.md` · Next: `phase-06-04-stock-documents-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 6.2 is built (see `TODO.md` → Done). This step adds the correction documents.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/inventory.md
- docs/CONCEPT.md §49, §50 (business background)

## Task
1. `return.py`: RETURN into RETURNED or QUARANTINED; inspection action → STATUS_CHANGE to AVAILABLE / DAMAGED / scrap-pending.
2. `adjustment.py`: ± with mandatory reason code; optional one-step approval by setting (replaced by the approval engine in 9.1 — mark `# FUTURE(9.1)`); sensitive permission.
3. `status_change.py`: from status → to status in the same location with reason.
4. API: `/returns/` (+ inspect), `/adjustments/`, `/status-changes/`. Event `inventory.adjusted`.

**Do not touch:** screens (6.4); audit adjustments (12.2); disposal (12.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- One DB transaction per posting; lock balance rows in the order (warehouse, location, item, lot, unit, status); any failure writes nothing.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.

## Acceptance criteria
- [ ] Returned stock is not available until inspected (test)
- [ ] Adjustment without reason → 400
- [ ] Status change moves quantity between statuses only (test)
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `TODO.md`: move "6.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(inventory): 6.3 returns with inspection, adjustments, status changes (backend)` with footer `Refs: 6.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
