# Phase 7.3: Identification policies (Disabled / Optional / Required)

> Smart Inventory · Phase 7 — Barcode, QR and scanning · Previous: `phase-07-02-scan-components.md` · Next: `phase-07-04-mass-scan-pwa.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 7.2 is built (see `TODO.md` → Done). Administrators decide where identification is disabled, optional or required; the server enforces it.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/identification.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §2, §35 (business background)

## Task
1. IdentificationPolicy (technology, level org/warehouse/item type/item, value) + resolver (item > item type > warehouse > organization).
2. Posting validation hook: when REQUIRED for the line's context, the line must carry scanned identifiers; OPTIONAL accepts both.
3. Admin screen like `theme.html#settings`.
4. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** RFID/BLE policies' hardware (16.x).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Everything must work with no hardware. Barcode/RFID/BLE only identify stock; hardware never changes official stock or the official location.
- React is never the security boundary: hide buttons with `useCan()`, but the API must reject the call anyway.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.

## Acceptance criteria
- [ ] Precedence test across four levels
- [ ] REQUIRED: a manual line is rejected by the API even if the UI is bypassed
- [ ] With everything DISABLED the full e2e suite still passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 7.3")
- `TODO.md`: move "7.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(identification): 7.3 identification policies (disabled / optional / required)` with footer `Refs: 7.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
