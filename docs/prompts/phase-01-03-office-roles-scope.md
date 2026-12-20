# Phase 1.3: Office roles, role types and scope

> Phase 1 Organisation and access · Branch `feat/br-1.3-office-roles-scope` · Next: `phase-01-04-mini-hrm.md` · ★ use your strongest model and review carefully

## Context
Every office gets roles from templates (`SSAE-CML`, `SK-CML`, `AEN-CML`, `SAEN-CML`, `DEN1-CTG`…). Each role has a type (Monitoring / SSAE-WAY end user), a dashboard type and an office scope that becomes the core role-assignment scope.

## Read first
- AGENTS.md (rules: follow them strictly)
- docs/upstream/SI-AGENTS.md (core rules)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/br_org.md (rules 2–5)
- docs/REQUIREMENTS.md §4
- docs/DATABASE.md (officeroletemplate, brroleprofile)
- docs/upstream/SI-AGENTS.md (rbac, effective_scope)

## Task
1. Models `OfficeRoleTemplate`, `BrRoleProfile` (DATABASE.md). Migration. Seed templates per level: HQ → DG, ADG-INFRA (MONITORING, HQ, SUBTREE); ZONE → CE, ACE (MONITORING, HQ, SUBTREE); DIV → DEN (MONITORING, DEN, SUBTREE); SUBDIV → AEN, SAEN (MONITORING, SUBDIV, SUBTREE); SSAEWAY → SSAE (END_USER, INCHARGE, SELF), SK (END_USER, KEEPER, SELF); plus a requester template on SSAEWAY → REQ (END_USER, MOBILE, SELF, own-records only). Each template lists permission codes (from module docs).
2. `services.create_office_roles(office)` (called by `create_office`), `refresh_role_scope(profile)` → writes the core role / assignment scope (org-unit subtree or explicit list) through core rbac services; `on_office_tree_changed()` refreshes affected profiles (auto_include) in one transaction.
3. `selectors.py`: `user_offices(user)` (SSAE/WAY offices visible), `office_qs(user)`, `assert_office_access(user, office)` raising core NotFound (404), `user_dashboard_type(user)`.
4. API (`views.py`, `serializers.py`, thin): `GET /br/offices/tree/`, `POST/PATCH /br/offices/`, `GET/POST/PATCH /br/offices/{key}/roles/` (create role from template or custom, set scope extras/excludes, map flags), `GET /br/me/scope/` (offices, dashboard type, role names, demo flag).
5. Retro-fit seed: roles for all seeded offices.
6. Tests (mandatory): AEN-CML sees exactly Laksam + Cumilla; DEN1-CTG sees the 6 SSAE/WAY under it; SSAE-CML sees only Cumilla; adding a new SSAE/WAY under AEN/SAEN Cumilla appears in AEN-CML, DEN1-CTG, CE-E, HQ scopes automatically; excluded office disappears; object outside scope → 404.

## Do not touch
- Never compute scope in the frontend; never accept office ids without `assert_office_access`.
- Anything not needed for this sub-phase.

## Rules (written out so this prompt stands alone)
- This repo is a fork of Smart Inventory: never edit core (`backend/core/**`, existing `backend/apps/**`, existing frontend files outside `features/br-*`, `theme/br/`, `layouts/br/`). If you need a core change, write `docs/change-requests/UPSTREAM-NNN.md` and stop.
- Business logic only in `services.py` (queries in `selectors.py`); views, serializers and components stay thin.
- Office scope on every queryset and endpoint via `br_org.selectors` (from 1.3); objects outside scope → 404.
- User-changeable rules go to the settings registry; approvals go through the core approval engine with BR resolvers.
- All stock changes through core posting; never write ledger/balance rows.
- Never edit or delete migrations; never commit secrets.

## Acceptance criteria
- [ ] All scope tests pass (list them by name in the report)
- [ ] `/br/me/scope/` returns dashboard type per role
- [ ] API.md rows for 1.3 filled
- [ ] Tests added for every new service function and endpoint (incl. a scope test where data is office-bound); `make test` passes
- [ ] `make lint` passes
- [ ] Migrations created where models changed; no existing migration edited
- [ ] No core file changed

## Update docs (required)
- docs/DATABASE.md
- docs/API.md
- docs/modules/br_org.md
- docs/MANUALS.md (TC-SCOPE rows)
- TODO.md: move "1.3" to Done (and "1.4" to Next)
- CHANGELOG.md: add an entry under Unreleased

## Commit
`feat(br): 1.3 Office roles, role types and scope` with footer `Refs: 1.3`. Merge to `master` when green.

## Finish with
The report format from AGENTS.md (✅ / ➡️ / 📋 / ⚠️ + acceptance table with evidence).
