# Phase 1.7: Phase 1 review: scope regression and manual tests

> Phase 1 Organisation and access · Branch `feat/br-1.7-phase1-review` · Next: `phase-02-01-email-sms-adapters.md`

## Context
Close phase 1: prove scope cannot leak, finish manual test cases, tag.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- AGENTS.md (Definition of done)
- docs/MANUALS.md
- all phase 1 prompts (1.1–1.6)

## Task
1. Re-read prompts 1.1–1.6; for each acceptance criterion find the test or command that proves it; add what is missing.
2. Add `backend/apps/br_org/tests/test_scope_matrix.py`: for every seeded role type, every BR endpoint built so far returns only in-scope offices (parametrised).
3. Fill MANUALS.md TC-ORG and TC-SCOPE rows; run them once and fill the result column.
4. Update CHANGELOG (Unreleased → `br-0.2-org`), tag `br-0.2-org`.

## Do not touch
- No new features.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Scope matrix test passes
- [ ] Every phase-1 acceptance criterion has evidence in the report
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md
- CHANGELOG.md
- TODO.md
- TODO.md: move "1.7" to Done (and "2.1" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 1.7 Phase 1 review: scope regression and manual tests` with footer `Refs: 1.7`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
