# Phase 13.3: Print templates and numbering administration

> Smart Inventory · Phase 13 — Integration and customization · Previous: `phase-13-02-accounting-hr.md` · Next: `phase-13-04-profiles-search-subscriptions.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 13.2 is built (see `TODO.md` → Done). Each client prints documents in its own official layout without code changes.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/integration.md (printing)
- docs/modules/settings_registry.md
- docs/DECISIONS.md D-013
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §67 (business background)

## Task
1. Create `backend/apps/printing/`: PrintTemplate (doc type, language, html, css, version, is_default, paper size), sandboxed rendering with a documented context per document type.
2. Default bn and en templates for: requisition & issue note (with copy labels), stock in/out, GRN, PO, transfer, delivery challan, gate pass, verification sheet, report header; signature blocks.
3. Editor with live preview on a sample document, version history and rollback; every print button switches to templates.
4. Number series admin UI polish (pattern, prefix, reset, preview next number).
5. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** drag-and-drop designer (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Client differences are settings/custom fields/templates/profiles — never `if client == …` code.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.

## Acceptance criteria
- [ ] Templates cannot reach unsafe attributes (test)
- [ ] Every printable document renders with defaults in bn and en (test loops over doc types)
- [ ] Rollback restores the previous version
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 13.3")
- `docs/modules/integration.md`
- `TODO.md`: move "13.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(printing): 13.3 print templates and numbering administration` with footer `Refs: 13.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
