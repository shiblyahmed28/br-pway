# Phase 6.1: Challan and gate pass (Bangla government forms)

> Phase 6 Documents and reports · Branch `feat/br-6.1-challan-gatepass` · Next: `phase-06-02-bre1730-generator.md`

## Context
Every issue and transfer prints a Bangla government challan like the real Tongi sample and `theme.html#challan`; gate pass uses the same layout.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html#challan
- docs/modules/br_reports.md (rule 5)
- docs/upstream (core report/print engine, WeasyPrint fonts)

## Task
1. `br_reports/templates/br/challan.html` (+ gate_pass.html) for WeasyPrint with bundled Bangla font; emblem from `docs/images/gov-emblem.png` if present else dashed placeholder; office line, number (`br.challan`), date (Bangla digits), recipient (office or person), table (SL, description + code + pool, grade, quantity with Bangla words — implement `bangla_number_words()` with tests up to crores, decimals for ft-in rendered as ফুট-ইঞ্চি), remarks (order text / work description), three signature blocks (names/designations from employees), QR (verification URL `/v/challan/<code>` — use the QR lib SI already has; else record a D-BR entry).
2. Public verification page `/v/challan/<code>` shows minimal info (number, date, offices, item count) without login.
3. Register as core print templates for issue/transfer docs; API rows 6.1.
4. Tests: words function, PDF renders (page count, text contains number), verification page.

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
- [ ] PDF screenshot matches the mockup layout
- [ ] `bangla_number_words(150)` = 'একশত পঞ্চাশ'
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/modules/br_reports.md
- TODO.md: move "6.1" to Done (and "6.2" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 6.1 Challan and gate pass (Bangla government forms)` with footer `Refs: 6.1`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
