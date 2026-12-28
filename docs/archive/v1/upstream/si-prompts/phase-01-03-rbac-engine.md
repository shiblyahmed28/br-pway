# Phase 1.3: RBAC engine: permission registry, roles, scoped assignments

> Smart Inventory · Phase 1 — Organizations, users and RBAC · Previous: `phase-01-02-users-keycloak-admin.md` · Next: `phase-01-04-rbac-enforcement.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 1.2 is built (see `TODO.md` → Done). This step builds the single authorization engine: permissions registered in code, roles with a default scope, assignments that inherit or override the scope, and `effective_scope()`. Warehouse lists become real in 4.2 when warehouses exist.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/rbac.md (catalogue + reference scenario)
- docs/DECISIONS.md D-008
- docs/DATABASE.md §2 (rbac tables)
- docs/CONCEPT.md §10, §11, §12, §13, §14 (business background)

## Task
1. Create `backend/core/rbac/`: permission registry (`permissions.py` in each app registers codes with bn/en names, sensitive flag, concept alias); `python manage.py sync_permissions` (also run by `seed_demo`).
2. Models: Permission, Role (org, names, default_scope_type, default_org_unit), RolePermission, RoleWarehouseScope (warehouse FK added in 4.2 — create the table then, leave a `# FUTURE(4.2)`), RoleAssignment (user, role, scope_mode INHERIT/ORGANIZATION/ORG_UNIT/WAREHOUSES, org_unit, valid_from/to, granted_by, reason).
3. `selectors.effective_scope(user, org, permission) -> Scope` (ALL or set of org-unit ids now; warehouse ids after 4.2): union of active assignments, validity dates honoured, per-request cache + Redis cache keyed by `rbac_version:<org>` (bumped on every role/assignment change).
4. Services: create/edit role, assign/revoke with the can't-grant guard (granter must hold every permission of the role in a scope that contains the target scope; nobody edits own assignments), audited.
5. Seeder: default roles from `docs/REQUIREMENTS.md` §4 per organization (editable copies) and the demo assignments from `docs/MANUALS.md` (warehouse parts completed in 4.2).

**Do not touch:** DRF permission classes and retrofitting endpoints (1.4); screens (1.5); warehouse lists (4.2); approval roles (9.1).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Authorization = permission + warehouse scope via `core.rbac.selectors.effective_scope()`. Out-of-scope objects return 404, missing permission 403. Lists, totals, exports and notifications include only in-scope warehouses.
- Write an audit entry (via `core.audit` services) for every create/update/deactivate, posting, approval and export.

## Acceptance criteria
- [ ] User with two roles gets the union (test)
- [ ] Expired assignment ignored (test)
- [ ] Can't-grant guard: permission and scope (tests)
- [ ] Self-assignment blocked (test)
- [ ] Removing an assignment changes `effective_scope` on the next call (cache bump test)
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 1.3")
- `docs/modules/rbac.md`: catalogue and rules as built
- `TODO.md`: move "1.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(rbac): 1.3 rbac engine: permission registry, roles, scoped assignments` with footer `Refs: 1.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
