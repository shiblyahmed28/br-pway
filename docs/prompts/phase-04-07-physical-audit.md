# Phase 4.7: Physical audit (stock verification)

> Phase 4 Store work · Branch `feat/br-4.7-physical-audit` · Next: `phase-04-08-stock-approvals-ui.md`

## Context
Count sheets per office/pool, counted quantities, differences with reasons, approval chain, adjustment posting.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html#audit
- docs/modules/br_store.md

## Task
1. Models `AuditSheet`, `AuditLine` (system qty snapshot at start).
2. Services: start (snapshot), print count sheet PDF (WeasyPrint, Bangla), enter counts, submit → chain `br.chain.audit_adj`, post adjustments on approval.
3. UI `AuditPage.tsx` per mockup.
4. Tests: differences only post for changed lines; snapshot unaffected by later postings (warn if stock moved during audit).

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
- [ ] Approved audit posts adjustments equal to differences
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/MANUALS.md
- TODO.md: move "4.7" to Done (and "4.8" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 4.7 Physical audit (stock verification)` with footer `Refs: 4.7`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
