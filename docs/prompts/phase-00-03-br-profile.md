# Phase 0.3: BR defaults: terminology, module switches, settings keys

> Phase 0 Fork and brand · Branch `feat/br-0.3-br-profile` · Next: `phase-00-04-seed-framework.md`

## Context
SI is generic. BR uses its own words (SSAE/WAY instead of warehouse, চালান, চাহিদাপত্র) and does not use some SI modules. This step applies BR defaults through SI's settings registry and terminology features, from one idempotent command.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/upstream/SI-AGENTS.md (settings registry, feature flags, terminology)
- docs/REQUIREMENTS.md §3, §4
- every docs/modules/br_*.md table "Settings"

## Task
1. Create `backend/apps/br_org/management/commands/br_setup.py` (idempotent; `--dry-run` prints a diff). It must:
   - a) set terminology overrides (bn/en): Warehouse → SSAE/WAY; Store keeper → স্টোর কিপার; Requisition → চাহিদাপত্র; Delivery challan → চালান; Item category → আইটেম গ্রুপ; Stock pool → স্টক ক্যাটাগরি; Grade → অবস্থা (ধরণ).
   - b) switch off SI module flags not used by BR in this PoC: purchase orders/supplier management, outbound pick/pack, putaway, RFID/BLE, custody (only if SI built them); keep requisitions, approvals, transfers, identification, analytics.
   - c) register every BR settings key listed in `docs/modules/*.md` (tables "Settings") with type, default, bn/en label, and the module that owns it. Put the definitions in each app's `settings_defs.py` and have `br_setup` load them all.
   - d) register BR permission codes listed in the module docs through SI's permission registry (`<app>/permissions.py`).
   - e) create the BR organisation if missing (name বাংলাদেশ রেলওয়ে / Bangladesh Railway), set default language bn, timezone Asia/Dhaka, currency BDT, default theme br-gov.
2. Call `br_setup` from `seed_br_demo` (0.4) and document running it once on a fresh install.
3. Tests: running twice changes nothing the second time; an admin-changed setting is not overwritten (reported as conflict).

## Do not touch
- Do not delete SI modules or their code; only switch flags.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] `python manage.py br_setup` twice → second run reports 0 changes
- [ ] All settings keys from the module docs exist in the registry with bn/en labels (test iterates the docs' keys list stored in `br_org/settings_index.py`)
- [ ] Switched-off SI menus are hidden for the BR org
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- each module doc only if a key/permission name changed
- docs/DEPLOY.md (run br_setup once)
- TODO.md: move "0.3" to Done (and "0.4" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 0.3 BR defaults: terminology, module switches, settings keys` with footer `Refs: 0.3`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
