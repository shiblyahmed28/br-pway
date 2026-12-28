# Phase 16.1: Hardware adapter layer and simulators

> Smart Inventory · Phase 16 — Hardware: RFID and BLE (optional) · Previous: `phase-15-04-ai-eval.md` · Next: `phase-16-02-rfid-tracking.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 15.4 is built (see `TODO.md` → Done). Build only if a client needs RFID/BLE; the system is complete without it. Device → adapter → hardware event → business event, testable without hardware. Module flags `rfid`, `ble`.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/hardware.md
- docs/DECISIONS.md D-016
- docs/CONCEPT.md §86, §88 (business background)

## Task
1. Create `backend/apps/hardware/`: HardwareDevice (type, warehouse, zone location, adapter, encrypted credentials), ingest endpoint with device credentials, HardwareEvent (raw payload, append-only, dedup hash).
2. Mapping service tag/beacon → identifier → unit/lot → business events DETECTED / ENTERED_ZONE / LEFT_ZONE.
3. CLI simulators producing realistic reads; device health page.
4. Build an adapter interface plus a `MockAdapter`; a setting chooses the implementation. The real adapter comes later.

**Do not touch:** vendor SDKs (per client).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Everything must work with no hardware. Barcode/RFID/BLE only identify stock; hardware never changes official stock or the official location.

## Acceptance criteria
- [ ] Duplicate hardware event ignored (test)
- [ ] Unknown tag logged, not an error (test)
- [ ] Hardware events never post stock (test)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 16.1")
- `docs/modules/hardware.md`
- `TODO.md`: move "16.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(hardware): 16.1 hardware adapter layer and simulators` with footer `Refs: 16.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
