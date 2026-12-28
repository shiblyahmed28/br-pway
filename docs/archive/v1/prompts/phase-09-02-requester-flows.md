# Phase 9.2: Requester screens (request, track, return, alerts)

> Phase 9 Mobile app · Branch `feat/br-9.2-requester-flows` · Next: `phase-09-03-officer-mobile.md`

## Context
Requester home (ready items first, tiles), pick items with +/- and category chips, work details chips/km/collector, tracking timeline, my requests list, return unused, alerts — per `mobile.html` screens 2–6.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/mobile.html
- docs/modules/br_mobile.md (rules)
- docs/API.md (4.5 requisitions)

## Task
1. Mobile endpoints `/br/m/requester/home/`, `/br/m/items/?q=&group=` (stock as In stock/Low/Out), create requisition (reuses 4.5 service), my requests, request detail timeline, return request.
2. Screens per mockup; optimistic UI; works on slow 3G (no charts, small payloads).
3. Push placeholder: register device endpoint stores token (PUSH deliveries stay pending).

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
- [ ] Requester creates a request; SSAE sees it on desktop (integration/E2E)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/API.md
- docs/MANUALS.md
- TODO.md: move "9.2" to Done (and "9.3" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 9.2 Requester screens (request, track, return, alerts)` with footer `Refs: 9.2`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
