# Phase 10.3: Deploy to the demo VM

> Phase 10 Demo hardening · Branch `feat/br-10.3-vm-deploy` · Next: `phase-10-04-tor-compliance-tag.md`

## Context
Deploy following SI's deploy doc plus BR additions (maps file, Gmail, BR settings).

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/DEPLOY.md
- docs/upstream/SI-DEPLOY.md

## Task
1. Ask the human for VM, domain/port and Gmail app password (to put in .env on the VM, never in git).
2. Follow DEPLOY.md step by step; tick each step in a new section 'Deployment log' in DEPLOY.md.
3. Smoke script `deploy/br/smoke.sh` (health, login page, /maps range request, /api/v1/br/config/).
4. Backup job verified (restore test on a copy).

## Do not touch
- Never paste secrets into docs or chat logs.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Smoke script green on the VM
- [ ] Backup restore tested
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/DEPLOY.md
- TODO.md: move "10.3" to Done (and "10.4" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 10.3 Deploy to the demo VM` with footer `Refs: 10.3`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
