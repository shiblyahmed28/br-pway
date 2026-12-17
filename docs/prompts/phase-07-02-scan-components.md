# Phase 7.2: Scan input, camera scanner and scan resolve

> Smart Inventory · Phase 7 — Barcode, QR and scanning · Previous: `phase-07-01-labels.md` · Next: `phase-07-03-identification-policies.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 7.1 is built (see `TODO.md` → Done). This step lets any USB/Bluetooth scanner or a phone camera add lines to documents.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/identification.md
- docs/DECISIONS.md D-018
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §33, §34 (business background)

## Task
1. `components/ScanInput`: always-focus option, keyboard-wedge burst detection (inter-key timing), prefix/suffix stripping (setting), sound/vibration feedback, `aria-live` result.
2. `components/CameraScanner`: `BarcodeDetector` where available, `@zxing/browser` fallback (record the dependency in DECISIONS), torch toggle, permission handling (HTTPS or localhost).
3. `/scan/resolve/` → item/lot/unit/location with scope check (out of scope = not found).
4. Wire the scan box into stock in/out/return/transfer forms (scan adds or increments a line); lines record `identification_method` MANUAL/SCAN/CAMERA and scanned values.
5. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** policies (7.3); mass sessions (7.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Everything must work with no hardware. Barcode/RFID/BLE only identify stock; hardware never changes official stock or the official location.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.

## Acceptance criteria
- [ ] Burst detection distinguishes a scanner from typing (unit test with simulated keys)
- [ ] Out-of-scope barcode resolves as not found
- [ ] Playwright: simulated scanner input adds and increments lines
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `TODO.md`: move "7.2" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(identification): 7.2 scan input, camera scanner and scan resolve` with footer `Refs: 7.2`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
