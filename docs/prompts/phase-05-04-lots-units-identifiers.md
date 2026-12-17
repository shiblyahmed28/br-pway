# Phase 5.4: Lots, serialized units with OIDs, identifier abstraction

> Smart Inventory · Phase 5 — Inventory engine · Previous: `phase-05-03-valuation.md` · Next: `phase-05-05-inventory-read-api.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 5.3 is built (see `TODO.md` → Done). This step supports lot- and serial-tracked stock with readable OIDs and nested units, and introduces the identifier abstraction that barcode, RFID and BLE will all use.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/inventory.md
- docs/DECISIONS.md D-016, B15
- docs/CONCEPT.md §27, §28, §29, §30, §31, §101 (business background)

## Task
1. InventoryLot (lot_no, mfg/expiry, supplier, attributes; unique per item) and InventoryUnit (oid, serial, parent_unit, status, current_warehouse/current_location = official, last_detected_location/at/source/confidence, custodian party, acquired cost). Add the lot/unit FKs to lines, movements and balances.
2. OID from number series `INV-{YYYY}-{SEQ:6}` (prefix setting).
3. InventoryIdentifier (target ITEM/LOT/UNIT/LOCATION, technology BARCODE/QR/RFID/BLUETOOTH/OTHER, value, symbology, is_primary, is_internal, is_active; unique per technology among active); internal identifier auto-created per unit and location.
4. Posting integration: LOT items need a lot; SERIALIZED lines are qty 1 per unit; issuing/moving a parent moves its children in the same transaction; detaching a child is an explicit action; cycles prevented; posting updates official location/status only.
5. API: `/lots/`, `/units/` (+ children, history), `/identifiers/`.

**Do not touch:** labels (7.1); scanning (7.2); hardware detection updates (16.x).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Stock changes only through `backend/apps/inventory/services/posting.py::post_transaction()`. Posted movements are never updated or deleted; corrections are reversal transactions.
- Everything must work with no hardware. Barcode/RFID/BLE only identify stock; hardware never changes official stock or the official location.

## Acceptance criteria
- [ ] Serialized receipt of 3 units creates 3 OIDs, each balance qty 1 (test)
- [ ] Issuing a parent moves its children (test)
- [ ] Duplicate active identifier rejected; reuse after deactivation allowed (tests)
- [ ] Posting never writes `last_detected_*` (test)
- [ ] Stock tests exist for: happy path, insufficient stock (nothing written), two concurrent posts (one wins), idempotent replay, reversal; `make ledger-verify` passes
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 5.4")
- `docs/modules/inventory.md`
- `TODO.md`: move "5.4" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(inventory): 5.4 lots, serialized units with oids, identifier abstraction` with footer `Refs: 5.4`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
