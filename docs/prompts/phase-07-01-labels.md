# Phase 7.1: Barcode/QR generation and label printing

> Smart Inventory · Phase 7 — Barcode, QR and scanning · Previous: `phase-06-08-phase6-manual-tests.md` · Next: `phase-07-02-scan-components.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 6.8 is built (see `TODO.md` → Done). This step prints reliable labels for items, lots, units and locations from the identifiers created in 5.4.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/identification.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §31, §32 (business background)

## Task
1. Create `backend/apps/identification/`: Code 128 and QR rendering (server-side SVG/PNG), QR payload `SI:<type>:<value>`.
2. LabelTemplate (size e.g. 50×25 mm, 100×50 mm, A4 3×8 sheet; fields; language) + simple editor with preview; `LabelPrinterAdapter` rendering PDF (WeasyPrint, bundled Bangla font) and raw ZPL; print history.
3. Register external (supplier) barcodes as extra identifiers with duplicate detection.
4. Bulk print buttons on item list, receipt detail, location tree, unit list.
5. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.
6. Build an adapter interface plus a `MockAdapter`; a setting chooses the implementation. The real adapter comes later.

**Do not touch:** scanning (7.2); RFID encoding (16.x).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Everything must work with no hardware. Barcode/RFID/BLE only identify stock; hardware never changes official stock or the official location.
- Every visible string has `en` and `bn` i18n keys; user-entered names have `name_en` + optional `name_bn`; Bangla must render in UI, PDF and Excel.

## Acceptance criteria
- [ ] Generated Code 128 and QR decode back to the same value (test with a decoder)
- [ ] Bangla text extractable from the label PDF (test)
- [ ] Duplicate external barcode rejected
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 7.1")
- `docs/modules/identification.md`
- `TODO.md`: move "7.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(identification): 7.1 barcode/qr generation and label printing` with footer `Refs: 7.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
