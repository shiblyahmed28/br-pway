# Phase 4.9: Phase 4 review and milestone v0.1-store

> Phase 4 Store work · Branch `feat/br-4.9-phase4-review` · Next: `phase-05-01-transfer-backend.md`

## Context
Close phase 4: one SSAE/WAY can run day to day. Evidence for every criterion, manual tests, tag.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- prompts 3.1–4.8
- docs/MANUALS.md

## Task
1. Audit every acceptance criterion of 3.x and 4.x; add missing tests.
2. Extend scope matrix test to all new endpoints.
3. Write MANUALS demo steps 2–6 (settings, SK login, direct out, approvals, recovered).
4. Run TC-STORE manually; log results.
5. CHANGELOG → `v0.1-store`; tag `v0.1-store`.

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
- [ ] All green; tag created
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md
- CHANGELOG.md
- TODO.md
- TODO.md: move "4.9" to Done (and "5.1" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 4.9 Phase 4 review and milestone v0.1-store` with footer `Refs: 4.9`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
