# Phase 3.5: Excel import / export with dry-run

> Smart Inventory · Phase 3 — Master data · Previous: `phase-03-04-masterdata-ui.md` · Next: `phase-03-06-phase3-manual-tests.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 3.4 is built (see `TODO.md` → Done). Go-live needs bulk data. This step adds safe, repeatable imports for all masters with a dry-run and an error file.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/integration.md (imports)
- docs/DECISIONS.md D-011
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §89, §90 (business background)

## Task
1. Create `backend/apps/imports/`: ImportJob (+ rows, entity, file hash, mode ALL_OR_NOTHING / PER_ROW, status, counts), Celery task: upload → validate → dry-run report → commit.
2. Entity adapters calling the **same services** as the UI: UOM, conversions, categories (path column), item types, items (custom fields as columns), suppliers, parties (warehouses and locations are added in 4.2). Upsert by business code.
3. Templates per entity (bn/en headers, example row, validation lists) and export of current data with the same columns (round-trip).
4. Error file XLSX (row, column, message bn/en). Same file hash + entity → 'already imported' warning.
5. `features/imports/`: wizard Upload → Preview errors → Commit, job history.
6. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** opening stock import (6.1); external system sync (13.1).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.

## Acceptance criteria
- [ ] Dry-run writes nothing (test)
- [ ] Re-importing the same file changes nothing (test)
- [ ] 10,000-item import < 2 minutes in the test environment (marked slow)
- [ ] Export → import round-trip produces no changes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 3.5")
- `docs/modules/integration.md`: imports section
- `TODO.md`: move "3.5" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(imports): 3.5 excel import / export with dry-run` with footer `Refs: 3.5`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
