# Phase 1.6: Users and roles screens (mini HRM UI)

> Phase 1 Organisation and access · Branch `feat/br-1.6-users-roles-ui` · Next: `phase-01-07-phase1-review.md`

## Context
Admin screens for employees/users and the role editor (dashboard type, SSAE/WAY scope tree with auto-include, permission matrix, map flags), plus sections & gangs, like `theme.html#users`.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/mockup/theme.html#users
- docs/modules/br_org.md
- docs/API.md (1.3, 1.4)

## Task
1. `features/br-org/UsersPage.tsx`: tabs Users | Roles; filters (search, office, role type); table per mockup; status chips (Active / Locked); `UserForm` drawer (bn/en name, employee no, designation, mobile, email, office, role select filtered by office, photo & signature upload via core files).
2. `RoleEditor.tsx`: dashboard type select, scope tree (offices grouped DEN → AEN → SSAE/WAY with checkboxes, default from scope mode, extras/excludes shown), auto-include checkbox, permission matrix (module × view/create/approve, generated from the permission registry grouped by module), map view/edit toggles.
3. `GangsPage.tsx`: sections and gangs per office (SSAE sees own office).
4. Menu entries (প্রশাসন → ব্যবহারকারী ও রোল; SSAE: দৈনন্দিন কাজ → গ্যাং).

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
- [ ] Creating a user sends the set-password notification (logged for now)
- [ ] Changing a role's scope immediately changes what that user sees (manual test)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/MANUALS.md (TC-ORG users/roles)
- TODO.md: move "1.6" to Done (and "1.7" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 1.6 Users and roles screens (mini HRM UI)` with footer `Refs: 1.6`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
