# Phase 6.1: Opening stock (manual and Excel)

> Smart Inventory · Phase 6 — Stock documents and transfers · Previous: `phase-05-07-phase5-manual-tests.md` · Next: `phase-06-02-stock-in-out.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 5.7 is built (see `TODO.md` → Done). This step lets an administrator load opening stock — always as a transaction.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/inventory.md (transaction types)
- docs/modules/integration.md (imports)
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §43 (business background)

## Task
1. `apps/inventory/services/documents/opening.py`: OPENING document → PostingRequest (permission `inventory.opening.post`, sensitive); once per item+warehouse unless setting `inventory.allow_additional_opening`; value required when valuation needs it; lots/units captured.
2. Opening import adapter in `apps/imports` (dry-run, error file) using the same service.
3. Screen in `features/inventory/`: opening stock grid (manual) + 'Import from Excel' using the 3.5 wizard. Setup checklist item now links here.
4. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** other documents (6.2–6.3).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- One DB transaction per posting; lock balance rows in the order (warehouse, location, item, lot, unit, status); any failure writes nothing.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.

## Acceptance criteria
- [ ] Opening twice for the same item+warehouse rejected unless the setting is on (test)
- [ ] Excel opening with one bad row: dry-run shows it, commit after fix posts once
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/modules/inventory.md`
- `docs/API.md`
- `TODO.md`: move "6.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(inventory): 6.1 opening stock (manual and excel)` with footer `Refs: 6.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
