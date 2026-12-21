# Phase 5.2: Store-to-store transfer (UI)

> Phase 5 Transfers and purchase · Branch `feat/br-5.2-transfer-ui` · Next: `phase-05-03-purchase-requisition.md`

## Context
Transfer page like `theme.html#transfer`: workflow strip, 'where is it in stock' finder, active transfers; order drawer; dispatch / receive / inspection forms; shortcut from a short requisition.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html#transfer
- docs/API.md (5.1)

## Task
1. `features/br-transfer/TransferPage.tsx`, `FinderCard.tsx`, `OrderDrawer.tsx` (prefilled order text, carrier select, inspection checkbox), `TransferDetailPage.tsx` (timeline, dispatch/receive/inspect actions per role), request form for SSAE.
2. Requisition detail (4.5) shortage → opens request form prefilled.
3. Menu entries for store and monitoring roles.

**UI rule:** Use `docs/mockup/theme.html` and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n files `frontend/src/i18n/{bn,en}/br-*.json` (Bangla wording from the mockup).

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
- [ ] Screenshots of finder, order drawer, detail timeline
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md (TC-TRANSFER)
- TODO.md: move "5.2" to Done (and "5.3" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 5.2 Store-to-store transfer (UI)` with footer `Refs: 5.2`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
