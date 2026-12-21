# Phase 4.8: Current stock (6 states) and approvals inbox

> Phase 4 Store work · Branch `feat/br-4.8-stock-approvals-ui` · Next: `phase-04-09-phase4-review.md`

## Context
Current stock by item × pool × grade with the 6 states, sanction/reorder flags and value; monitoring 'stock search' across scope; a single approvals inbox for all BR document types.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html#stock and #approvals
- docs/modules/br_store.md

## Task
1. Selector `stock_view(user, filters)` over core balances (scope!), with states unrestricted/reserved/QI/blocked/returns/in-transfer, sanction scale, reorder level, value (rate × qty × grade factor).
2. API `/br/stock/` with filters (office multi, pool, grade, gauge, below reorder, out of stock, search) and xlsx/pdf export.
3. API `/br/approvals/inbox/` aggregating pending steps for the caller from core approval engine across BR doc types (type, no, office, details, why-you, waiting time, link).
4. UI `CurrentStockPage.tsx` (office picker for monitoring roles), `ApprovalsPage.tsx` with tabs per type and approve/view actions.
5. Menu entries.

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
- [ ] AEN-CML stock search lists only Laksam + Cumilla
- [ ] Approvals inbox shows the over-limit child from 4.2
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/MANUALS.md
- TODO.md: move "4.8" to Done (and "4.9" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 4.8 Current stock (6 states) and approvals inbox` with footer `Refs: 4.8`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
