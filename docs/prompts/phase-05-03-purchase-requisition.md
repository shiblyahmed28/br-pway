# Phase 5.3: Purchase requisition (backend + UI)

> Phase 5 Transfers and purchase · Branch `feat/br-5.3-purchase-requisition` · Next: `phase-06-01-challan-gatepass.md`

## Context
SSAE/WAY → AEN/SAEN → DEN (configurable, CE above threshold) → awaiting supply → stock in against PR → closed. No committee.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_purchase.md
- docs/mockup/theme.html#pr

## Task
1. Models + migration; services (create/edit draft, submit with chain `br.chain.pr` + CE threshold, approve with reduced qty, cancel by DEN, receipt hook from 4.4 updates qty_received, auto-close).
2. API + UI (`PurchaseRequisitionPage.tsx` list with stage chip and received progress; form/detail with timeline; stock-in 'against PR' picker lists open PR lines).
3. Events; tests.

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
- [ ] PR approved → partial stock in → PARTLY_RECEIVED → rest → CLOSED (test)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/DATABASE.md
- docs/MANUALS.md
- TODO.md: move "5.3" to Done (and "6.1" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 5.3 Purchase requisition (backend + UI)` with footer `Refs: 5.3`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
