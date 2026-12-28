# Phase 10.2: Demo script and end-to-end tests

> Phase 10 Demo hardening · Branch `feat/br-10.2-demo-script-e2e` · Next: `phase-10-03-vm-deploy.md`

## Context
Write the final click-by-click demo script and automate its main path.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/REQUIREMENTS.md §2
- docs/MANUALS.md

## Task
1. MANUALS.md demo script steps 1–12 with exact clicks, users and expected screens.
2. Playwright E2E `e2e/br-demo.spec.ts` covering steps 1–9 (OTP read from Mailpit API).
3. Full manual run; log results; fix or log bugs as BUG-NNN.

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
- [ ] E2E green
- [ ] Manual run logged
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md
- TODO.md (bugs)
- TODO.md: move "10.2" to Done (and "10.3" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 10.2 Demo script and end-to-end tests` with footer `Refs: 10.2`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
