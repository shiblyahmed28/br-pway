# Phase 5.6: Screens: stock enquiry, ledger viewer, item stock tab

> Smart Inventory · Phase 5 — Inventory engine · Previous: `phase-05-05-inventory-read-api.md` · Next: `phase-05-07-phase5-manual-tests.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 5.5 is built (see `TODO.md` → Done). This step builds the read screens for stock.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/inventory.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §39 (business background)

## Task
1. `features/inventory/`: stock enquiry page like `theme.html#stock` (filters, saved filters, totals row, export buttons placeholder until 8.4), drill-down to locations and units; ledger viewer; transaction detail (header, lines, movements, Audit tab, Reverse action with `ConfirmDangerous`).
2. Item detail Stock tab and Ledger tab (from the 3.4 placeholders); unit detail (history, children tree, identifiers); lot list with expiry filter.
3. `components/QtyInput` (decimal string, UOM select, base qty hint), `MoneyText` (৳, Bangladeshi grouping, Bangla digits option).
4. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** document entry screens (6.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.
- Quantities `NUMERIC(18,6)`, money `NUMERIC(20,6)`, JSON decimals as strings; never `float`.

## Acceptance criteria
- [ ] Numbers render with Bangladeshi grouping and Bangla digits in Bangla mode
- [ ] Reverse asks for a reason and type-to-confirm
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/modules/inventory.md`: Screens
- `TODO.md`: move "5.6" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(inventory): 5.6 screens: stock enquiry, ledger viewer, item stock tab` with footer `Refs: 5.6`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
