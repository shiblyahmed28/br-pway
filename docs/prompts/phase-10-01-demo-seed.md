# Phase 10.1: Realistic demo data

> Phase 10 Demo hardening · Branch `feat/br-10.1-demo-seed` · Next: `phase-10-02-demo-script-e2e.md`

## Context
Seed that tells the demo story: all offices and roles, users from MANUALS, cleaned item master, opening stock for all active SSAE/WAY, 3 months of transactions, transfers, PRs, returns (mixed statuses), map demo data.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/REQUIREMENTS.md §2
- docs/MANUALS.md (credentials)
- all seeds.py so far

## Task
1. Seed steps for transactions using services (never direct ledger writes) with a fixed random seed; volumes realistic (per office 40–220 issues/month); Cumilla/Laksam scenario data exactly as the demo story; November returns: most submitted, Cumilla draft, some not submitted.
2. `seed_br_demo --reset` ≤ 3 minutes on a laptop.
3. Check dashboards look like the mockup proportions.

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
- [ ] Fresh `make seed-br-reset` → every demo-story step possible
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md
- docs/DATABASE.md (Seed data)
- TODO.md: move "10.1" to Done (and "10.2" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 10.1 Realistic demo data` with footer `Refs: 10.1`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
