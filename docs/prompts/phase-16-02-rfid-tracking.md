# Phase 16.2: RFID zone tracking and location mismatch

> Smart Inventory · Phase 16 — Hardware: RFID and BLE (optional) · Previous: `phase-16-01-hardware-layer.md` · Next: `phase-16-03-ble-tracking.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 16.1 is built (see `TODO.md` → Done). Use RFID to see where tagged items really are, without ever silently changing official stock.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/hardware.md
- docs/modules/warehouse_ops.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §83, §84, §85, §101 (business background)

## Task
1. Detection handler updates `last_detected_*` only.
2. Mismatch rules (detected zone ≠ official location for > N minutes) → LocationMismatch + notification; resolution: confirm move (a normal posting by a user), investigated, ignore.
3. RFID-assisted physical audit (bulk read fills counts) and gate check against the gate pass.
4. Mismatch screens.
5. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** real-time maps (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Everything must work with no hardware. Barcode/RFID/BLE only identify stock; hardware never changes official stock or the official location.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.

## Acceptance criteria
- [ ] Detection never changes the official location (test)
- [ ] Confirm move goes through posting and is audited (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 16.2")
- `docs/modules/hardware.md`
- `TODO.md`: move "16.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(hardware): 16.2 rfid zone tracking and location mismatch` with footer `Refs: 16.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
