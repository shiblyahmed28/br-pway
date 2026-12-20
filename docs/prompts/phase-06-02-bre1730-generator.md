# Phase 6.2: B.R.E/1730 monthly return generator

> Phase 6 Documents and reports · Branch `feat/br-6.2-bre1730-generator` · Next: `phase-06-03-monthly-return-workflow.md` · ★ use your strongest model and review carefully

## Context
Generate the official monthly return per office from the ledger: sections per pool with own page numbering, item × grade rows, several receipt/issue entries per row with reference/whom/work/voucher, ft-in, Bangla digits; PDF and Excel.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_reports.md (rule 1–2)
- docs/mockup/theme.html#monthly (paper preview)

## Task
1. `br_reports/bre1730.py`: `build_return(office, period)` → data model (sections → rows → receipts[], issues[]) from core ledger + BR infos (receipt reference = source batch/transfer/PR/recovered; issue to whom = gang/person/office; to what work = work description; voucher = challan no).
2. PDF template `bre1730.html` (A4 landscape; header exactly as module doc; repeating table header; section title per pool; page numbering `Page n of m` per section and overall; signature block; verification code).
3. Excel export with the same columns (openpyxl), Bangla font name set, merged headers.
4. Test: closing = opening + receipts − issues for every row vs ledger for seeded month; ft-in formatting; row ordering (by item serial within pool).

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
- [ ] Seeded November return for Cumilla renders (PDF + XLSX attached to report)
- [ ] Balance test passes
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/modules/br_reports.md
- TODO.md: move "6.2" to Done (and "6.3" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 6.2 B.R.E/1730 monthly return generator` with footer `Refs: 6.2`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
