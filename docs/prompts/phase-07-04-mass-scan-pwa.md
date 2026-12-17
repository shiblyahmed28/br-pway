# Phase 7.4: Mass stock in / out sessions and PWA scan screens

> Smart Inventory · Phase 7 — Barcode, QR and scanning · Previous: `phase-07-03-identification-policies.md` · Next: `phase-07-05-phase7-manual-tests.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 7.3 is built (see `TODO.md` → Done). This step makes high-volume scanning fast on a phone or handheld.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/identification.md
- docs/mockup/theme.html (route #scan)
- docs/mockup/README.md and docs/mockup/theme.html
- docs/CONCEPT.md §45, §48 (business background)

## Task
1. ScanSession model (server-side, survives reload, expires after 12 h setting) with lines and results VALID / ALREADY_ISSUED / NOT_FOUND / OUT_OF_SCOPE.
2. Mass stock-in: header (item, lot, location, cost, supplier) on the first row propagates to following rows unless changed; scan or generate serials/OIDs; review → one RECEIPT.
3. Mass stock-out: live counters Scanned · Valid · Already issued · Not found, remove line, confirm → one ISSUE to a receiver.
4. PWA: manifest, icons, service worker caching the app shell for scan routes (no offline posting — `# FUTURE`).
5. Mobile-first screens exactly like `theme.html#scan` (44 px controls, sticky action bar).
6. Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md` (Ant Design tokens from `frontend/src/theme/`). Add no new colours, fonts or UI libraries. Every new string gets `en` and `bn` keys; every page has loading, empty and error states and works at 360 px.

**Do not touch:** offline queue (FUTURE); RFID bulk read (16.2).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- Mutating endpoints require an `Idempotency-Key` header: a replay returns the first response; the same key with a different body returns 409.
- One DB transaction per posting; lock balance rows in the order (warehouse, location, item, lot, unit, status); any failure writes nothing.

## Acceptance criteria
- [ ] Already-issued unit flagged and excluded (test)
- [ ] Propagation rule correct when a later row overrides (test)
- [ ] 500-unit mass issue posts in < 3 s (test, marked slow)
- [ ] Playwright at 360 px: mass stock-out flow
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] UI matches the mockup in all four themes and in Bangla and English; usable at 360 px; i18n parity check passes
- [ ] `make e2e` passes, including the new Playwright spec for this step
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 7.4")
- `docs/modules/identification.md`
- `TODO.md`: move "7.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(identification): 7.4 mass stock in / out sessions and pwa scan screens` with footer `Refs: 7.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
