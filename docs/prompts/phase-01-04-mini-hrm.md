# Phase 1.4: Mini HRM: employees, designations, sections, gangs, user creation

> Phase 1 Organisation and access · Branch `feat/br-1.4-mini-hrm` · Next: `phase-01-05-organogram-ui.md`

## Context
Users are created by the Admin (no HRM integration in this PoC). Requesters (Mate/Keyman/Wayman) belong to gangs with km ranges under sections of an SSAE/WAY (from the Daily Note).

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_org.md
- docs/DATABASE.md (designation, employee, section, gang)
- docs/modules/br_comms.md (set-password link)
- docs/mockup/theme.html#users

## Task
1. Models `Designation`, `Employee`, `Section`, `Gang` + migration. Mobile normalisation (`01[3-9]XXXXXXXX` → `+8801…`) and uniqueness; email uniqueness (case-insensitive).
2. `services.create_employee`, `update_employee`, `create_login(employee, role_profiles, actor)` → creates the Keycloak user through SI's Keycloak admin adapter (username = email or normalised mobile), links core user, assigns roles, then calls `br_comms` set-password link **through an interface** `SetPasswordNotifier` defined here with a temporary implementation that logs the link (2.2 replaces it with the OTP service). `deactivate_login`.
3. `import_employees --file x.csv` (columns documented in the command help) with row-level error report.
4. API: CRUD `/br/employees/`, `/br/designations/`, `/br/sections/`, `/br/gangs/`, `POST /br/users/` (create login), `POST /br/users/{id}/reset/` (send new set-password link). Permissions `br.hrm.manage`; SSAE may manage gangs/employees of own office if granted `br.hrm.manage_own`.
5. Seed: designations (DG, ADG, CE, ACE, DEN, SAEN, AEN, SSAE/Way, SAE/Way, UDA, Computer Operator, Mate, Keyman, Wayman), Cumilla sections (লাকসাম – কুমিল্লা, কুমিল্লা – ময়নামতি) and gangs ৭৪–৭৭ with km ranges from the mockup, demo users from MANUALS.md (password `Demo@1234` set directly for demo only).
6. Tests: duplicate mobile refused; SSAE of another office cannot edit Cumilla gangs; login creation assigns roles and triggers notifier.

## Do not touch
- Do not store passwords in BR tables; Keycloak owns them.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] Demo users from MANUALS.md can log in
- [ ] CSV import reports row errors without partial writes (atomic)
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/DATABASE.md
- docs/API.md
- docs/MANUALS.md (credentials, TC-ORG rows)
- TODO.md: move "1.4" to Done (and "1.5" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 1.4 Mini HRM: employees, designations, sections, gangs, user creation` with footer `Refs: 1.4`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
