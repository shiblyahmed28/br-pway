# Phase 6.4: Report catalogue (stock group) and report page

> Phase 6 Documents and reports · Branch `feat/br-6.4-reports-stock` · Next: `phase-06-05-reports-transactions.md`

## Context
Register BR reports in core's report engine with Bangla layouts like the pilot PDFs; catalogue page like `theme.html#reports`. This prompt: catalogue page + stock reports.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/REQUIREMENTS.md §8
- docs/mockup/theme.html#reports
- docs/upstream (core report engine API)

## Task
1. Catalogue registry `br_reports/catalogue.py` (code, group, bn/en name, filters, formats, permission).
2. Reports: Current stock, Stock overview (by office hierarchy), Stock register (opening, purchase, return to store, in other, issued, damage, out other, current), Opening stock, Reorder & out-of-stock, Dead stock — each scope-filtered; PDF (Bangla header 'বাংলাদেশ রেলওয়ে' + office), XLSX, DOCX (core exporter or python-docx with D-BR entry).
3. UI `ReportsPage.tsx` (common filters bar, grouped cards, preview drawer, download buttons).
4. Tests: each report respects scope; totals match selectors.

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
- [ ] 6 stock reports download in 3 formats for Cumilla (files attached)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/modules/br_reports.md
- docs/API.md
- TODO.md: move "6.4" to Done (and "6.5" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 6.4 Report catalogue (stock group) and report page` with footer `Refs: 6.4`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
