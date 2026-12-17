# Phase 16.3: BLE asset tracking

> Smart Inventory · Phase 16 — Hardware: RFID and BLE (optional) · Previous: `phase-16-02-rfid-tracking.md` · Next: `/audit-phase 16` then `/phase-done 16` (Claude Code), or the phase checklist in `docs/prompts/README.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 16.2 is built (see `TODO.md` → Done). Track high-value returnable assets with BLE beacons: last seen and missing alerts.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/hardware.md
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §87 (business background)

## Task
1. Beacon identifiers (technology BLUETOOTH) linked to units; gateway readings → zone estimate (strongest RSSI with smoothing) + confidence.
2. Last-seen views; missing alert after N hours (setting); custody view (who holds it vs where it was seen).
3. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** precise indoor positioning (FUTURE).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Everything must work with no hardware. Barcode/RFID/BLE only identify stock; hardware never changes official stock or the official location.

## Acceptance criteria
- [ ] Smoothing avoids zone flapping on noisy RSSI (test)
- [ ] Missing alert raised once and cleared when seen (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 16.3")
- `docs/modules/hardware.md`
- `TODO.md`: move "16.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(hardware): 16.3 ble asset tracking` with footer `Refs: 16.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
