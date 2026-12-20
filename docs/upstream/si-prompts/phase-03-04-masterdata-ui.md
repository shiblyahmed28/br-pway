# Phase 3.4: Screens: master data and setup checklist

> Smart Inventory · Phase 3 — Master data · Previous: `phase-03-03-suppliers-parties.md` · Next: `phase-03-05-imports.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 3.3 is built (see `TODO.md` → Done). This step builds the master data screens and the guided setup checklist.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/masterdata.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §18, §21, §22 (business background)

## Task
1. `features/masterdata/`: UOMs & conversions; category tree (drag to move, like the tree in `theme.html#warehouse`); item types; brands; manufacturers; suppliers; parties.
2. Items: list (search box, filters, column chooser), detail with tabs General · UOM · Custom fields · Attachments · Audit (Stock tab placeholder) like `theme.html#item`, form rendering custom fields dynamically; custom field admin.
3. Shared pickers in `components/`: `ItemPicker` (search by SKU/name/legacy code), `PartyPicker`, `SupplierPicker`.
4. Setup checklist page (organization profile, fiscal year, email test, UOMs, categories, item types, items, warehouses, locations, roles & assignments, opening stock — items later in the list link to screens that appear in later steps).
5. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** imports (3.5); warehouses (4.3).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.

## Acceptance criteria
- [ ] Item created with a custom field, then found by searching its Bangla name (Playwright)
- [ ] Locked fields are read-only with the explanation shown in `theme.html#item`
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/modules/masterdata.md`: Screens
- `TODO.md`: move "3.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(masterdata): 3.4 screens: master data and setup checklist` with footer `Refs: 3.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
