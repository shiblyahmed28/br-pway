# Phase 1.1: Organizations, org units, fiscal years, memberships (backend)

> Smart Inventory · Phase 1 — Organizations, users and RBAC · Previous: `phase-00-05-quality-seed-celery.md` · Next: `phase-01-02-users-keycloak-admin.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 0.5 is built (see `TODO.md` → Done). Organizations are the top-level owner of all data from day one (D-002). This step builds the models, the organization header check and the isolation test harness.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/organizations.md
- docs/DATABASE.md §2
- docs/API.md §1 and §3
- docs/DECISIONS.md D-002
- docs/CONCEPT.md §5, §6 (business background)

## Task
1. Create `backend/core/organizations/` (models, services.py, selectors.py, api/, permissions.py, tests/): Organization, OrgUnit (tree, type), CostCentre, FiscalYear, OrganizationMembership (one default per user — partial unique index).
2. Make `OrgOwnedModel.organization` a real FK (NOT NULL) and add `for_org()` to the base queryset.
3. DRF hook (authentication follow-up or middleware) resolving `X-Organization-Id`: must be an active membership (super admin bypass) → sets `request.organization`; missing header → user's default membership; none → 403.
4. Services: create/update organization (brand colour contrast ≥ 4.5:1), org unit tree with cycle-safe move, `fiscal_year_for(date, org)` (start month setting default 7).
5. API under `/api/v1/`: organizations, org-units (tree), cost-centres, fiscal-years, memberships. Until 1.4, only super admin may write (temporary check, marked `# FUTURE(1.4)`).
6. Isolation harness in `backend/tests/isolation/`: fixture with two organizations and helper `assert_isolated(url_name)` that every later step uses.
7. Seeder: organizations `SPECTRUM-DEMO` (Spectrum Demo Ltd.) and `DEMO-2`, org units (Head Office, Accounts Section, ICT Division, Chattogram Region).

**Do not touch:** screens (1.5); cross-organization reports (13.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Masters are deactivated (`is_active=False`), users are deactivated, the ledger is never deleted.

## Acceptance criteria
- [ ] Non-member organization header → 403; other organization's object → 404 (isolation harness)
- [ ] `fiscal_year_for(2026-06-30)` = 2025-26 and `fiscal_year_for(2026-07-01)` = 2026-27 (test)
- [ ] Org unit moved under its own descendant → 400
- [ ] Brand colour with low contrast → 400
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 1.1")
- `docs/modules/organizations.md`: as built
- `TODO.md`: move "1.1" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(organizations): 1.1 organizations, org units, fiscal years, memberships (backend)` with footer `Refs: 1.1`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
