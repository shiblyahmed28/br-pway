# Phase 5.1: Store-to-store transfer (backend)

> Phase 5 Transfers and purchase · Branch `feat/br-5.1-transfer-backend` · Next: `phase-05-02-transfer-ui.md` · ★ use your strongest model and review carefully

## Context
SSAE requests → AEN/SAEN (or DEN across sub-divisions) finds stock in scope and orders → source dispatches with challan, gate pass, carrier → in transit → optional inspection → receive with shortage.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_transfer.md
- docs/DATABASE.md §br_transfer
- docs/upstream (core transfers: dispatch/receive, in-transit state)

## Task
1. Models per DATABASE.md + migration.
2. Services: `create_request`, `availability(user, item, grade, qty, pool=None)` (scope-filtered, spare = unrestricted − reorder, distance by haversine of office coords), `order(request_line, source_office, qty, order_text, carrier, inspection_flag)` with resolver choosing the lowest common office (sub_division/division/zone) — the caller must hold that post for both offices or 403/404; creates core transfer document; `dispatch` (In-Charge enforcement TRANSFER_DISPATCH, challan + gate pass numbers), `receive(qty_received, shortage_reason)`, inspection (`assign_team`, `submit_report`, `approve_report`) when required; a shortage (dispatched − received > 0) creates a write-off proposal at the **source** office through the damage chain, referencing the transfer.
3. Events per module doc.
4. Tests: finder scope; DEN required across AEN; inspection on/off; shortage path; concurrency (two orders exceeding spare).

## Do not touch
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Laksam → Cumilla scenario passes end-to-end (test)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/DATABASE.md
- docs/modules/br_transfer.md
- TODO.md: move "5.1" to Done (and "5.2" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 5.1 Store-to-store transfer (backend)` with footer `Refs: 5.1`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
