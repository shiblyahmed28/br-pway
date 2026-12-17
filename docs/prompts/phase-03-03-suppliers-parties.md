# Phase 3.3: Suppliers and receiver parties (backend)

> Smart Inventory · Phase 3 — Master data · Previous: `phase-03-02-items-custom-fields.md` · Next: `phase-03-04-masterdata-ui.md`
> Runs in Claude Code (Opus) or any agent (Codex, Kilo Code, Copilot, Antigravity, OpenRouter models). It stands on its own.

## Context
Smart Inventory is a self-hosted, ledger-driven inventory and warehouse system (Django 6.1 + DRF, PostgreSQL 18, React 19 + TypeScript + Ant Design 6, Keycloak SSO, Celery/Redis, Docker Compose), Bangla + English. Everything up to 3.2 is built (see `TODO.md` → Done). This step adds the counterparties for stock in and stock out: suppliers, customers and every receiver type in the concept.

## Read first
- AGENTS.md (rules: follow them strictly)
- TODO.md
- docs/STRUCTURE.md
- docs/modules/masterdata.md
- docs/CONCEPT.md §24, §47 (business background)

## Task
1. Supplier model (code, names bn/en, contact person, phone, email, address, TIN/BIN, rating, custom fields; no bank account numbers).
2. Party model with party_type USER, EMPLOYEE, DEPARTMENT, OFFICE, EXTERNAL_PERSON, CONTRACTOR, ORGANIZATION, CUSTOMER, OTHER and optional link to user/employee/org unit; service `party_for(obj)` creates linked parties lazily; linked parties show the linked record's current name.
3. API: `/suppliers/`, `/parties/` (search across types).
4. Seeder: 15 suppliers, parties for departments and demo employees, 5 customers/sites.

**Do not touch:** supplier evaluation (FUTURE); screens (3.4).

## Rules that matter most here
- Every business row has `organization_id`; every queryset filters by the active organization. Another organization's object returns 404.
- Do not build anything listed under 'Do not touch'. Leave a `# FUTURE(<id>):` comment at the extension point.
- Masters are deactivated (`is_active=False`), users are deactivated, the ledger is never deleted.

## Acceptance criteria
- [ ] Party linked to an employee shows the employee's current name (test)
- [ ] Deactivated supplier rejected on new documents (service test with a stub document)
- [ ] Every new endpoint declares a permission and has tests for: allowed (2xx), no permission (403), out of scope or other organization (404), invalid input (400/422); the authorization-matrix test covers the new URLs
- [ ] Tests added and `make check` passes (pytest, ruff, black, mypy, import-linter, eslint, tsc, vitest)
- [ ] Migrations created for model changes; no existing migration edited

## Update docs (required)
- `docs/API.md`: the real endpoints, permission codes and the screen that uses each
- `docs/DATABASE.md`: tables/columns/constraints built in this step (mark "built in 3.3")
- `docs/modules/masterdata.md`
- `TODO.md`: move "3.3" to Done (note anything left TBD)
- `CHANGELOG.md`: add an entry under Unreleased

## Commit
One commit on `master` (D-019): `feat(masterdata): 3.3 suppliers and receiver parties (backend)` with footer `Refs: 3.3`.

## Finish with
The report format from `AGENTS.md` (✅ Completed / ➡️ Next / 📋 Next to-do / ⚠️ Needs you), then a table with every acceptance criterion marked PASS or FAIL with evidence (test name or command output), files changed, commands to run, anything left TBD, and the commit hash.
