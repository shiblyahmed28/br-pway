# Phase 6.5: Report catalogue (transactions, issue, requisition, ledger, consumption)

> Phase 6 Documents and reports · Branch `feat/br-6.5-reports-transactions` · Next: `phase-06-06-scheduled-reports.md`

## Context
Remaining ToR/pilot reports.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/REQUIREMENTS.md §8
- prompt 6.4 output

## Task
1. Reports: Direct stock in, Direct stock out, Stock out by employee, My issued items, Item issue by item, Item issue by employee, Requisition list, Requisition by employee, Entitlement, Stock ledger (per item running balance), Ledger summary (movement types: opening, purchase, audit in, receive, issue return, direct in, grant, transfer in, issue, transfer out, damage, audit out, direct out, closing), Ledger detail, Consumption all/detail, Purchase report, Transfer report, Return & recovered, Damage write-off, Physical stock entry, Stock adjustment.
2. Tests for each (scope + a totals check).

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
- [ ] All catalogue entries listed in REQUIREMENTS §8 exist (test comparing lists)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/modules/br_reports.md
- TODO.md: move "6.5" to Done (and "6.6" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 6.5 Report catalogue (transactions, issue, requisition, ledger, consumption)` with footer `Refs: 6.5`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
