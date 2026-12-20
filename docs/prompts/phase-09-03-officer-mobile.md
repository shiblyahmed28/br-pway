# Phase 9.3: SSAE and officer mobile screens

> Phase 9 Mobile app · Branch `feat/br-9.3-officer-mobile` · Next: `phase-10-01-demo-seed.md`

## Context
SSAE home (KPIs, quick stock out, scan, pending approvals), approve with partial quantities, AEN/SAEN mini dashboard — `mobile.html` screens 7–9.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/mobile.html (screens 7–9)
- docs/API.md (4.2, 4.5, 7.1)

## Task
1. Screens using existing APIs; quick stock out = simplified 2-step version of 4.3 (receiver + lines, then OTP) using the same service.
2. Camera barcode scan if core identification provides a scanner component.
3. Milestone: CHANGELOG `v0.3-mobile`, tag.

**UI rule:** Use `docs/mockup/mobile.html` (phone screens) and the tokens in `docs/mockup/README.md`. Add no new colours, fonts or UI libraries. All text through i18n (Bangla wording from the mockup).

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
- [ ] SSAE approves a request on mobile; requester tracking updates
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md
- CHANGELOG.md
- TODO.md: move "9.3" to Done (and "10.1" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 9.3 SSAE and officer mobile screens` with footer `Refs: 9.3`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
