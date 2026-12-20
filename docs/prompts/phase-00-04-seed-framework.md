# Phase 0.4: BR demo seed framework

> Phase 0 Fork and brand · Branch `feat/br-0.4-seed-framework` · Next: `phase-01-01-office-model.md`

## Context
Every BR phase adds demo data. This step creates the seed framework so each later prompt plugs in its own seed step, and `--reset` wipes only BR demo data.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/MANUALS.md (credentials table)
- docs/DATABASE.md (Seed data)
- docs/data/ (organogram-v7.json, items-526-raw.tsv, stations-demo.json)

## Task
1. Create `backend/apps/br_org/management/commands/seed_br_demo.py` with a step registry: each app may define `seeds.py` with functions decorated `@br_seed(order=NN, name='org')`. The command runs `br_setup`, then all steps in order, inside one transaction per step, printing a summary.
2. `--reset`: delete only rows created by the seed (mark them with a `seed_tag='br-demo'` in a BR side table `br_org_seedrecord(content_type, object_id)` or use natural keys) — never touch non-demo data; refuse to run `--reset` when `BR_DEMO_MODE` is false.
3. `--only <name>` runs a single step.
4. Add `make seed-br` / `make seed-br-reset` targets in `deploy/br/br.mk`.
5. Tests: seeding twice is idempotent; reset removes demo rows only.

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
- [ ] `make seed-br` twice → no duplicates
- [ ] `make seed-br-reset` refuses when BR_DEMO_MODE=false
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md (how to reset)
- TODO.md: move "0.4" to Done (and "1.1" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 0.4 BR demo seed framework` with footer `Refs: 0.4`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
