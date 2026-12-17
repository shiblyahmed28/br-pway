# Phase 5.3: Valuation: weighted average, FIFO, specific identification

> Smart Inventory · Phase 5 — Inventory engine · Previous: `phase-05-02-posting-service.md` · Next: `phase-05-04-lots-units-identifiers.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 5.2 is built (see `TODO.md` → Done). This step makes every movement carry a correct value using the organization's valuation method.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/inventory.md
- docs/DECISIONS.md D-007
- docs/CONCEPT.md §41, §42 (business background)

## Task
1. Organization `valuation_method` WEIGHTED_AVERAGE (default) / FIFO / SPECIFIC, locked after the first posting; setting `valuation.average_scope` ORGANIZATION or WAREHOUSE.
2. Models ItemValuation and CostLayer; strategies plugged **into** `post_transaction` (no second engine): WA recomputed on receipt and used for issues; FIFO consumes oldest layers (layers locked in order); SPECIFIC uses the lot/unit cost; transfers carry cost; reversal restores the original values/layers.
3. Extend `ledger_verify` to values.
4. Read API `/item-valuations/` gated by `inventory.stock.view_value`.

**Do not touch:** landed cost, revaluation (FUTURE); accounting export (13.2).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- Quantities `NUMERIC(18,6)`, money `NUMERIC(20,6)`, JSON decimals as strings; never `float`.

## Acceptance criteria
- [ ] CONCEPT §42 example reproduced exactly (test)
- [ ] FIFO issue across 3 layers; two concurrent FIFO issues never double-consume (test)
- [ ] Method cannot change after first posting (test)
- [ ] Value never negative; `ledger-verify` checks values
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 5.3")
- `docs/modules/inventory.md`: valuation
- `TODO.md`: move "5.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(inventory): 5.3 valuation: weighted average, fifo, specific identification` with footer `Refs: 5.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
